"""Import at the protected writer. Binds a frozen operation to one active native Run."""
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import ssl
import sys
from uuid import UUID, NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parent


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


# Historical identities are immutable release inputs. This opaque index only
# routes affected keys when the platform record is missing. It cannot grant a
# binding. Ordinary projects require neither a record nor a new index entry.
_COMPAT_SHA = "a72062a477a14f475683da29a54b5fd4deff4f073d112c1d6b4a80c8d1d0c94c"
_COMPAT_KEYS = frozenset((
    "1af31b072110be76147f67bd84c92f8dd0790e38a7b750464a38c583f0c3ec1e",
    "17e9ad5d6acaf4aacd6839ce2d778c170953a4b03441492ed21c3b7735b99d3d",
    "7cd1592b54fbdaa254ee80949bc812dc5c6c9b92e3e02a8da8db93a4f6e7f984",
    "08492045cd9f2dbb3e6c8aa34d771f7082c0109361411a1a184684edb98a836f",
    "a5df428c7b2a6155413f4259155f43d14a6149c9a490bc41d9aa5c0977b62422",
    "986ba0792f26faeb67fa684e1d91917a198a77c097c9043e69748b7de9837d16",
    "5fade53838673eb7aaba735a5a9a95548f6bff0b16ef5c65fb269e27658e1f83",
    "829b4d6aa6e53c63c0204740690f00bcfc364b795731d32e640be667f1488ccf",
    "656d225f56804a0397fcfd574a0015e0b6c52a092f0ba6d93e0f39fbefcb18c5",
))


def _compatibility_path():
    # The service and standalone clients receive a read-only adjacent release.
    # Only a source checkout uses the adjacent platform repository.
    root = ROOT
    if ROOT.name == "authorization" and ROOT.parent.name == "workflow-by-multica":
        root = ROOT.parents[1] / "multica-platform" / "authorization"
    return root / "operation-compatibility.json"


def _fingerprint(*key):
    return sha256(canonical(key)).hexdigest()


def _compatibility_keys(record):
    subject = record["subject"]
    project = subject["project_id"]
    return frozenset((
        _fingerprint(project, record["action"], subject),
        _fingerprint("execution", record["execution"]),
        *(_fingerprint("execution", value) for value in record["blocked"]),
        *(_fingerprint("scope", project, action) for action in record["protected_actions"]),
        _fingerprint("registration", project, subject["operation_id"].split("/", 1)[0]),
        _fingerprint("resource", project, subject["issue_id"], subject["resource"]),
        *(_fingerprint("version", project, value) for value in record["versions"]),
    ))


def _load_compatibility():
    path = _compatibility_path()
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing platform operation history")
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError("unreadable platform operation history") from exc
    if sha256(raw).hexdigest() != _COMPAT_SHA:
        raise ValueError("untrusted platform operation history")
    record = json.loads(raw)
    if record["schema"] != 1 or _compatibility_keys(record) != _COMPAT_KEYS:
        raise ValueError("wrong platform operation history version")
    return record


def _affected(cfg, execution):
    if _fingerprint("execution", execution) in _COMPAT_KEYS:
        return True
    if _fingerprint("scope", cfg.get("project"), cfg.get("action")) not in _COMPAT_KEYS:
        return False
    for subject in cfg.get("subjects", ()):
        project = cfg["project"]
        if (_fingerprint("registration", project, subject["operation_id"].split("/", 1)[0]) in _COMPAT_KEYS
                or _fingerprint("version", project, subject["version"]) in _COMPAT_KEYS
                or _fingerprint("resource", project, cfg["issue"], subject["resource"]) in _COMPAT_KEYS):
            return True
    return False


def check_compatibility(cfg, execution):
    """Protect a previously debited operation on both prepare and consume."""
    if not _affected(cfg, execution):
        return
    record = _load_compatibility()
    if execution in record["blocked"]:
        raise ValueError("operation already claimed")
    if execution != record["execution"]:
        if cfg["action"] in record["protected_actions"]:
            raise ValueError("must use original execution")
        return
    subject = record["subject"]
    if not (cfg.get("auto_bound") is True and cfg["action"] == record["action"]
            and cfg["agent"] == record["agent"]
            and all(cfg[k] == subject[k+"_id"] for k in ("workspace", "project", "issue"))
            and cfg["purpose"] == record["purpose"] and cfg["max_uses"] == record["max_uses"]
            and cfg["subjects"] == [subject] and cfg["executions"] == [execution]
            and cfg["valid_until"] and cfg["valid_until"] <= record["until"]):
        raise ValueError("wrong historical binding")


def operation(action, subject, project_id):
    if str(UUID(project_id)) != project_id:
        raise PermissionError("invalid native project")
    if not isinstance(subject, dict) or not all(
        isinstance(subject.get(k), str) and subject[k].strip() for k in ("operation_id", "resource", "version")
    ):
        raise PermissionError("missing immutable operation identity")
    digest = _fingerprint(project_id, action, subject)
    if digest in _COMPAT_KEYS:
        record = _load_compatibility()
        if (subject != record["subject"] or action != record["action"]
                or project_id != subject["project_id"]):
            raise ValueError("historical subject mismatch")
        return record["execution"]
    return str(uuid5(NAMESPACE_URL, "guard.operation/v1/" + digest))


def native_identity():
    task, token = os.getenv("MULTICA_TASK_ID"), os.getenv("MULTICA_TOKEN")
    if path := os.getenv("MULTICA_TASK_ENV_FILE"):
        if not Path(path).is_absolute():
            raise PermissionError("invalid task context")
        context = json.loads(Path(path).read_bytes())
        env = context["env"]
        if context["active"] is not True or task and task != env["MULTICA_TASK_ID"]:
            raise PermissionError("stale Run")
        task, token = env["MULTICA_TASK_ID"], env["MULTICA_TOKEN"]
    if str(UUID(task)) != task or not re.fullmatch(r"mat_[0-9a-f]{40}", token):
        raise PermissionError("native Run required")
    return task, token


def request(token, payload):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=str(ROOT / "cert.pem"))
    endpoint = json.loads((ROOT / "endpoint.json").read_bytes())
    conn = HTTPSConnection(endpoint["host"], endpoint["port"], timeout=12, context=context)
    try:
        conn.request("POST", "/v2/authorization", canonical(payload),
                     {"Authorization": "Bearer "+token, "Content-Type": "application/json"})
        response = conn.getresponse()
        # Recording discovery returns all bindings for this one actor, issue and
        # action, including history. Never treat the first page as complete.
        recording = (payload.get("mode") == "resolve" and payload.get("action") in
                     ("recording.claim", "recording.produce", "recording.rework"))
        limit = 256 * 1024 if recording else 8192
        data = response.read(limit + 1)
        if response.status in (401,403,404):
            raise PermissionError("Guard identity or scope not readable")
        if response.status != 200 or len(data)>limit:
            raise ConnectionError("Guard response unavailable")
        return json.loads(data)
    finally:
        conn.close()


def resolve(action):
    task, token = native_identity()
    result = request(token,dict(mode="resolve",task=task,action=action))
    actor = result["actor"]
    if (result["path"]!="enforced" or result["action"] != action or result["minimum"] < 2
            or actor["task"] != task or actor["agent"] != os.environ["MULTICA_AGENT_ID"]):
        raise PermissionError("unverified task")
    return actor,token,result["bindings"]


def authorize(action, execution, nonce, context, *, recheck=None):
    actor,token,rules=context
    matches = [c for c in rules if c["action"] == action and c["adapter"] == "external_effect"
               and all(c[k] == actor[k] for k in ("workspace","project","issue","agent"))
               and execution in c["executions"]]
    if len(matches) != 1:
        raise PermissionError("no unique enabled binding")
    cfg, = matches
    task=actor["task"]
    req = dict(task=task, scope=cfg["id"], execution=execution, mode="prepare",
               references={"review":cfg["review_ref"]}, version=None, ticket=None)
    if action == "sample.adopt":
        if not isinstance(nonce,str) or not re.fullmatch("[a-f0-9]{64}",nonce):
            raise PermissionError("missing native writer challenge")
        req["nonce"]=nonce
    for mode, status in (("prepare","prepared"), ("consume","committed")):
        if recheck is not None:
            recheck(cfg, execution)
        result = request(token, req)
        if not (result["mode"] == mode and result["result"] == status and result["reasons"] == []
                and result["execution"] == execution and result["scope"] == cfg["id"]
                and result["decision"] == cfg["decision_id"] and result["action"] == action
                and result["candidate"] == cfg["candidate"] and result["policy"] == cfg["policy"]
                and result["references"] == req["references"] and result["actor"]["task"] == task
                and all(result["actor"][k] == cfg[k] for k in ("workspace","project","issue","agent"))):
            raise PermissionError("action not confirmed")
        if mode == "prepare":
            if not re.fullmatch("[0-9a-f]{64}",result["version"]) or str(UUID(result["ticket"])) != result["ticket"]:
                raise PermissionError("invalid preparation")
            req.update(mode="consume",version=result["version"],ticket=result["ticket"])
        elif result["version"] != req["version"] or result["ticket"] is not None:
            raise PermissionError("invalid commit")
    return token, result.get("dispatch_signature"), dict(task=task, scope=cfg["id"], execution=execution, mode="report")


def run_protected(action, subject, effect):
    if action == "sample.adopt":
        raise PermissionError("sample adoption requires the writer challenge")
    return _execute(action, subject, None, effect)


def run_delegated(action, subject, nonce, effect):
    if action != "sample.adopt" or not nonce:
        raise PermissionError("unsupported delegated action")
    return _execute(action, subject, nonce, effect)


def run_attested(action, subject, effect, *, context=None):
    """Bind the persisted effect to original approval and independent review IDs."""
    require(action in ("artifact.freeze","cover.adopt","cover.produce"),"unsupported attested writer")
    return _execute(action, subject, None, effect, context=context, attested=True)


def _execute(action, subject, nonce, effect, *, context=None, attested=False, recheck=None):
    """The commit spends the attempt. A lost response or exception never retries the writer."""
    execution = "unresolved"
    try:
        if context is None:
            context = resolve(action)
        actor = context[0]
        for field in ("workspace","project","issue"):
            if subject.get(field+"_id",actor[field]) != actor[field]:
                raise PermissionError("foreign subject")
        execution = operation(action, subject, actor["project"])
        if attested:
            rule, = [r for r in context[2] if r["action"]==action and execution in r["executions"]]
            # The cover.produce resolver returns only the native scope. The
            # authority verifies its UUID against the answer during enrollment.
            if action == "cover.produce":
                require(rule["decision_id"] == rule["id"], "wrong native decision")
                source = str(UUID(hex=rule["id"].removeprefix("native_")))
                require(rule.get("authorization_source", source) == source, "wrong answer")
            else:
                source = rule["authorization_source"]
            review = rule["review_ref"]["id"]
            require(valid_uuid(source) and valid_uuid(review) and rule["id"]=="native_"+UUID(source).hex,
                    "missing native approval or review")
        token, signature, report = authorize(action, execution, nonce, context, **({"recheck": recheck} if recheck else {}))
        if nonce and not signature:
            raise PermissionError("missing Guard confirmation")
    except Exception as exc:
        raise PermissionError(f"Guard blocked {action} {execution} ({type(exc).__name__}); reconcile by ID") from None
    try:
        if attested:
            value = effect(execution, source, review)
        else:
            value = effect(signature, report["task"]) if nonce else effect()
    except BaseException:
        print(f"Guard outcome unknown {execution}; reconcile before retry", file=sys.stderr)
        raise
    try:
        result = request(token, report)
        if result != {"execution":execution, "status":"writer_returned"}:
            raise ValueError("unconfirmed report")
    except Exception:
        # Preserve the original writer result. Never make a transport failure repeat the effect.
        print(f"Guard report pending {execution}; reconcile by ID", file=sys.stderr)
    return value


def require(condition, reason):
    if not condition:
        raise PermissionError(reason)


def valid_uuid(value):
    return str(UUID(value)) == value


def valid_hash(value):
    return re.fullmatch("[0-9a-f]{64}",value) is not None


def verify(req, result, cfg):
    if req["mode"] == "receipt":
        require(
            result["execution"] == req["execution"]
            and result["scope"] == cfg["id"]
            and result["decision"] == cfg["decision_id"]
            and result["status"] in ("not_registered", "expired", "retired", "unconsumed", "registered", "unknown"),
            "wrong receipt",
        )
        return False
    actor = result["actor"]
    require(
        all(result[k] == cfg[k] for k in ("candidate", "action", "purpose", "policy"))
        and result["decision"] == cfg["decision_id"]
        and result["scope"] == req["scope"]
        and result["version"]
        and valid_hash(result["version"])
        and result["mode"] == req["mode"]
        and result["references"] == req.get("references")
        and result["execution"] == req.get("execution")
        and all(actor[k] == cfg[k] for k in ("workspace", "project", "issue", "agent"))
        and actor["task"] == req["task"]
        and valid_uuid(actor["user"])
        and valid_uuid(result["baseline"]["epoch"])
        and valid_hash(result["baseline"]["baseline_sha256"]),
        "authority binding mismatch",
    )
    if result["result"] == "blocked":
        return False
    require(
        result["reasons"] == []
        and type(result["remaining"]) is int
        and 0 <= result["remaining"] <= cfg["max_uses"],
        "invalid decision",
    )
    if req["mode"] == "prepare":
        return result["result"] == "prepared" and valid_uuid(result["ticket"])
    return (
        req["mode"] == "consume"
        and result["result"] == "registered"
        and result["version"] == req["version"]
        and result["ticket"] is None
    )


def invoke(req, cfg, token):
    result = request(token, req)
    return verify(req, result, cfg), result
