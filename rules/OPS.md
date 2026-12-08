# OPS - Operations

Code rules for operating the software. The format, the meaning of each field and how the
catalogue is used are in [`README.md`](README.md). Cite a rule by its identifier; never restate
it elsewhere.

The `OPS-LOG-*` rules are the code-level form of `RULE-LOGGING`. What a spec must say about
logging - destination, format, retention, how an `ERROR` reaches a human - stays in the
`spec-writing` skill, because it is a decision about the project, not a property of a line of
code.

## OPS-LOG-1 - One configured logger, never bare output

- **Severity:** High
- **Source:** CWE-778; OWASP Top 10:2025 A09
- **Check:** agent; tool:lint
- **Applies:** Always, except in a command-line tool's intended user-facing output.

Every log record goes through the one logger the spec names, configured once at startup.
`print`, `console.log` and writes to standard error are not logging: they have no level, no
timestamp, no destination and cannot be redacted centrally.

Bad:

```text
print("payment failed", order_id)
```

Good:

```text
log.error("payment failed", order_id=order_id, error=e)
```

## OPS-LOG-2 - Every caught failure is logged or re-raised

- **Severity:** High
- **Source:** CWE-390; CWE-778; OWASP Top 10:2025 A09; OWASP Top 10:2025 A10
- **Check:** agent; tool:lint
- **Applies:** The code catches an exception or receives an error result.

A catch that neither logs nor re-raises is a defect. A failure the code could not recover from
is logged at `ERROR` with the operation, its context and the stack trace. A failure it did
recover from - an expected condition such as a timeout answered from a cache, a retry that
succeeded - is logged at `WARNING` with the same context, so it is visible without paging
anyone; the spec names which conditions are expected. Every new failure path - a handler, an
external call, a background job - has such a record.

Bad:

```text
try: notify(user)
catch: pass
```

Good:

```text
try: notify(user)
catch e:
    log.error("notification failed", user_id=user.id, channel="email", error=e)
```

## OPS-LOG-3 - Secrets and personal data never reach a log

- **Severity:** Critical
- **Source:** CWE-532; CWE-359; OWASP Top 10:2025 A09; OWASP Top 10:2025 A01
- **Check:** agent
- **Applies:** Always.

Tokens, keys, passwords, signed payloads, payment details and personal data are redacted by the
logger itself, from a redaction list the spec names - not by each caller remembering to. A new
secret field is added to that list in the same change. A test feeds the logger each listed
secret and proves it does not come out (`RULE-NEGATIVE-TEST`).

Bad:

```text
log.info("login", user=user.email, password=password)
log.debug("request", headers=request.headers)   # Authorization included
```

Good:

```text
log.info("login", user_id=user.id)
log.debug("request", headers=request.headers)   # the logger strips Authorization
```

## OPS-LOG-4 - One top-level handler logs every unhandled failure

- **Severity:** High
- **Source:** CWE-755; OWASP Top 10:2025 A09; OWASP Top 10:2025 A10
- **Check:** agent
- **Applies:** The code is an application, a service, a worker or a scheduled job (a library without a process of its own is exempt).

Whatever escapes every local handler is caught once, at the entry point of the process, the
request, the job or the message, and logged at `ERROR` or above with its stack trace before the
unit of work ends.

Bad:

```text
main():
    run_bot()                      # a crash leaves no record
```

Good:

```text
main():
    try: run_bot()
    catch e:
        log.critical("bot stopped", error=e)
        raise
```

## OPS-LOG-5 - Startup records the version and the effective configuration

- **Severity:** Low
- **Source:** CWE-778
- **Check:** agent
- **Applies:** The code is an application, a service, a worker or a scheduled job.

The first record of a run names the version and the configuration actually in effect, with
secrets redacted, so that a later failure can be tied to what was running.

Bad:

```text
main():
    app.start()
```

Good:

```text
main():
    log.info("starting", version=VERSION, config=config.redacted())
    app.start()
```
