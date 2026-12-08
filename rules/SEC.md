# SEC - Security

Code rules for security. The format, the meaning of each field and how the catalogue is used
are in [`README.md`](README.md). Cite a rule by its identifier; never restate it elsewhere.

## SEC-AUTHZ-1 - Every access to a resource checks that the caller may act on that resource

- **Severity:** Critical
- **Source:** CWE-639; CWE-862; OWASP Top 10:2025 A01
- **Check:** agent
- **Applies:** The code reads, changes or deletes a resource identified by a value the caller supplies (an id in a path, a query or a body).

Authentication says who the caller is; it does not say the record with id 42 is theirs. The
ownership or permission check is made on the specific resource, on the server, for every
operation - reading included.

Bad:

```text
handler GET /invoices/{id}:
    require_logged_in()
    return db.invoices.find(id)
```

Good:

```text
handler GET /invoices/{id}:
    user = require_logged_in()
    invoice = db.invoices.find(id)
    if invoice is none or invoice.owner_id != user.id: return not_found()
    return invoice
```

## SEC-AUTHZ-2 - Access is denied by default

- **Severity:** High
- **Source:** CWE-862; CWE-276; OWASP Top 10:2025 A01
- **Check:** agent
- **Applies:** The code adds an endpoint, a handler, a message consumer, an admin action or a route.

A new entry point requires authentication and authorization unless it is explicitly and visibly
marked public. Forgetting an attribute must close the door, not open it.

Bad:

```text
app.route("/admin/export", export_all)      # protected only if someone remembers
```

Good:

```text
app.require_auth_for_all_routes()
app.route("/admin/export", export_all, role="admin")
app.route("/health", health, public=true)   # the exception is written down
```

## SEC-AUTHN-1 - Passwords are stored only as slow, salted hashes

- **Severity:** Critical
- **Source:** CWE-256; CWE-916; OWASP Top 10:2025 A04; OWASP Top 10:2025 A06
- **Check:** agent
- **Applies:** The code stores or verifies a password or another long-lived user secret.

Use the platform's adaptive password hash (Argon2id, scrypt, bcrypt or PBKDF2 with a current
work factor). Never plain text, reversible encryption or a fast hash such as SHA-256. Compare
in constant time through the library's verify function.

Bad:

```text
user.password = sha256(password)
```

Good:

```text
user.password_hash = argon2id.hash(password)
ok = argon2id.verify(user.password_hash, attempt)
```

## SEC-AUTHN-2 - A token is trusted only after full validation

- **Severity:** Critical
- **Source:** CWE-287; CWE-347; OWASP Top 10:2025 A07
- **Check:** agent
- **Applies:** The code accepts a session token, a signed token (JWT or similar), a webhook signature or signed init data.

Verify the signature with a fixed, expected algorithm and key, then the expiry, the issuer and
the audience. Never accept an unsigned token, never take the algorithm from the token itself,
and never read claims before the signature is verified.

Bad:

```text
claims = jwt.decode(token, verify=false)
user_id = claims["sub"]
```

Good:

```text
claims = jwt.decode(token, key=KEY, algorithms=["RS256"],
                    issuer=ISSUER, audience=AUDIENCE)   # raises on any failure
user_id = claims["sub"]
```

## SEC-INJ-1 - Untrusted data never becomes code or a command by concatenation

- **Severity:** Critical
- **Source:** CWE-89; CWE-78; CWE-90; CWE-94; OWASP Top 10:2025 A05
- **Check:** agent; tool:sast
- **Applies:** The code builds a database query, a shell or process command, an LDAP or XPath query, a template or an expression to evaluate.

Pass untrusted values as parameters - bound query parameters, an argument array instead of a
shell string, a template context instead of template source. Identifiers that cannot be bound
(a column to sort by) are chosen from an allow-list.

Bad:

```text
db.query("SELECT * FROM users WHERE name = '" + name + "'")
shell("convert " + filename + " out.png")
```

Good:

```text
db.query("SELECT * FROM users WHERE name = ?", [name])
run(["convert", filename, "out.png"])      # no shell
```

## SEC-INJ-2 - Untrusted data is encoded for the context it is written into

- **Severity:** High
- **Source:** CWE-79; CWE-116; OWASP Top 10:2025 A05
- **Check:** agent; tool:sast
- **Applies:** The code writes data that a user or an outside system controls into HTML, JavaScript, a URL, CSS, a header or a log line.

Rely on the framework's auto-escaping and keep it on. A raw-HTML sink (`innerHTML`, a
"trusted markup" type, a disabled-escaping flag) receives only content that was sanitized by a
maintained library, never by hand.

Bad:

```text
element.innerHTML = "<b>" + comment.text + "</b>"
```

Good:

```text
element.textContent = comment.text
```

## SEC-INPUT-1 - Input is validated where it crosses a trust boundary

- **Severity:** Medium
- **Source:** CWE-20; CWE-1284; OWASP Top 10:2025 A05
- **Check:** agent
- **Applies:** The code receives data from a request, a file, a message, an environment the project does not control, or another service.

Check type, length, range and format against an allow-list at the boundary, before the value
is used, and reject what does not fit. Validation in the client is a convenience, not a check.

Bad:

```text
amount = int(request.body["amount"])     # negative, zero or 10^12 all pass
transfer(amount)
```

Good:

```text
amount = parse_int(request.body["amount"])
if amount is none or not (1 <= amount <= MAX_TRANSFER_CENTS): return bad_request()
transfer(amount)
```

## SEC-PATH-1 - A path built from input stays inside its allowed directory

- **Severity:** High
- **Source:** CWE-22; CWE-73; OWASP Top 10:2025 A01; OWASP Top 10:2025 A06
- **Check:** agent; tool:sast
- **Applies:** The code opens, writes, deletes or serves a file whose name or path comes from input, including archive entries being extracted.

Resolve the full path, then check that it is inside the allowed base directory. Prefer
server-generated names; never trust a client-supplied name with separators or `..`.

Bad:

```text
return read_file(UPLOAD_DIR + "/" + request.query["name"])
```

Good:

```text
path = resolve(join(UPLOAD_DIR, request.query["name"]))
if not path.is_inside(UPLOAD_DIR): return not_found()
return read_file(path)
```

## SEC-SSRF-1 - Outbound requests to input-derived addresses go only to allowed hosts

- **Severity:** High
- **Source:** CWE-918; OWASP Top 10:2025 A01
- **Check:** agent
- **Applies:** The server fetches a URL, connects to a host or follows a redirect whose address comes from input.

Check the resolved address against an allow-list of hosts and schemes. Reject loopback,
private, link-local and cloud metadata addresses, and check again after every redirect.

Bad:

```text
image = http.get(request.body["avatar_url"])
```

Good:

```text
url = parse_url(request.body["avatar_url"])
if url.scheme != "https" or url.host not in AVATAR_HOSTS: return bad_request()
image = http.get(url, follow_redirects=false)
```

## SEC-SECRET-1 - No secret is written into the repository or the client

- **Severity:** Critical
- **Source:** CWE-798; CWE-540; OWASP Top 10:2025 A07; OWASP Top 10:2025 A01
- **Check:** tool:secrets; agent
- **Applies:** Always.

Passwords, API keys, tokens, private keys and connection strings with credentials are read from
the environment or a secret store at run time. Not in source, committed configuration, test
fixtures, sample files, container images or anything shipped to a browser or a mobile client.
An example configuration carries placeholders.

Bad:

```text
BOT_TOKEN = "7123456789:AAH...real..."
```

Good:

```text
BOT_TOKEN = env.require("BOT_TOKEN")
```

## SEC-CRYPTO-1 - Only vetted cryptography, used as intended

- **Severity:** High
- **Source:** CWE-327; CWE-328; CWE-330; CWE-338; OWASP Top 10:2025 A04
- **Check:** agent; tool:sast
- **Applies:** The code encrypts, signs, hashes for integrity, or generates a token, an id that must be unguessable, a key or a nonce.

Use the platform's cryptographic library and its high-level constructions (authenticated
encryption such as AES-GCM). No home-made algorithms, no MD5 or SHA-1 for security, no ECB
mode, no reused nonce, and every security-relevant random value comes from a cryptographically
secure generator.

Bad:

```text
reset_token = str(random.randint(0, 999999))
```

Good:

```text
reset_token = secure_random.token_urlsafe(32)
```

## SEC-DESER-1 - Untrusted data is never deserialized into arbitrary types

- **Severity:** Critical
- **Source:** CWE-502; OWASP Top 10:2025 A08
- **Check:** agent; tool:sast
- **Applies:** The code deserializes data that came from outside the process.

Use a data-only format (JSON, protobuf) mapped onto a fixed type. Never a serializer that
reads the type to construct from the input itself (native object serialization, polymorphic
type-name handling switched on, YAML with object tags).

Bad:

```text
obj = native_deserialize(request.body)
```

Good:

```text
order = json.parse(request.body, into=OrderDto)
```

## SEC-DEP-1 - No dependency with a known high-severity vulnerability

- **Severity:** High
- **Source:** CWE-1395; OWASP Top 10:2025 A03
- **Check:** tool:deps-vuln
- **Applies:** The project declares dependencies.

A dependency with a known Critical or High vulnerability is upgraded to a fixed version, or
its acceptance is recorded as a decision with the reason it is not exploitable here.
Dependencies come from the declared registry and are pinned exactly (`RULE-DEPENDENCIES`).

Bad:

```text
"some-parser": "^1.2.0"        # resolves to a version with a published advisory
```

Good:

```text
"some-parser": "1.4.3"         # the first version with the fix
```

## SEC-DATA-1 - Personal and secret data is not exposed in transit, in URLs or in responses

- **Severity:** High
- **Source:** CWE-200; CWE-319; CWE-359; CWE-598; OWASP Top 10:2025 A01; OWASP Top 10:2025 A04; OWASP Top 10:2025 A06; OWASP Cheat Sheet Series, Forgot Password
- **Check:** agent
- **Applies:** The code handles personal data, credentials or payment data, or sends data over a network.

Such data travels only over TLS, and a response returns only the fields the caller needs.
Personal data, passwords, session ids and long-lived tokens never go into a URL or a query
string: URLs end up in server logs, browser history and `Referer` headers.

The one exception is a link the project sends to the user on purpose - a password reset, an
e-mail confirmation, an invitation. Its token is single-use, random (`SEC-CRYPTO-1`),
short-lived, invalidated as soon as it is used, and the page it opens is served with a
`Referrer-Policy` that keeps it out of outgoing requests. Logging of any of this data is
`OPS-LOG-3`.

Bad:

```text
redirect("/profile?email=" + user.email + "&session=" + session_id)
return user                       # includes password_hash and phone
```

Good:

```text
token = reset_tokens.issue(user, single_use=true, ttl_minutes=RESET_TOKEN_TTL_MINUTES)
send_email(user, link=BASE_URL + "/reset?token=" + token)    # the exception, as specified
return {"id": user.id, "name": user.display_name}
```

## SEC-ERR-1 - Errors shown to a client reveal nothing internal

- **Severity:** Medium
- **Source:** CWE-209; CWE-497; OWASP Top 10:2025 A10; OWASP Top 10:2025 A01
- **Check:** agent
- **Applies:** The code returns an error to a user or an outside system.

The client gets a generic message and, at most, a correlation id. The stack trace, the query,
file paths, versions and configuration go to the log (`OPS-LOG-2`), not into the response.

Bad:

```text
catch e: return response(500, str(e) + "\n" + e.stack_trace)
```

Good:

```text
catch e:
    log.error("export failed", request_id=rid, error=e)
    return response(500, {"error": "internal error", "request_id": rid})
```

## SEC-CFG-1 - Security defaults stay on

- **Severity:** High
- **Source:** CWE-295; CWE-352; CWE-942; CWE-489; OWASP Top 10:2025 A02; OWASP Top 10:2025 A07; OWASP Top 10:2025 A01
- **Check:** agent; tool:sast
- **Applies:** The code configures TLS, cookies, CORS, CSRF protection, a framework's debug mode or security headers.

Certificate validation is never switched off. CSRF protection stays on for cookie-authenticated
state changes. CORS never combines a wildcard or reflected origin with credentials. Debug mode
and verbose error pages are off outside development. Session cookies are `Secure`, `HttpOnly`
and `SameSite`.

Bad:

```text
http.get(url, verify_tls=false)
cors(allow_origin=request.origin, allow_credentials=true)
```

Good:

```text
http.get(url)
cors(allow_origin=ALLOWED_ORIGINS, allow_credentials=true)
```
