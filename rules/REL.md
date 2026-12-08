# REL - Reliability and performance

Code rules for reliability and performance. The format, the meaning of each field and how the
catalogue is used are in [`README.md`](README.md). Cite a rule by its identifier; never restate
it elsewhere.

## REL-ERR-1 - A failure is handled where there is enough context to handle it

- **Severity:** Medium
- **Source:** CWE-396; CWE-755; OWASP Top 10:2025 A10
- **Check:** agent; tool:lint
- **Applies:** The code catches an exception or checks an error result.

Catch the specific failures this code can do something about: retry, fall back, translate into
a domain error. Everything else propagates to a caller that can, and finally to the top-level
handler (`OPS-LOG-4`). A catch-all is written only at a boundary - a request, a job, a message.
A failure that is caught must be logged or re-raised (`OPS-LOG-2`).

Bad:

```text
try:
    rate = fetch_rate(currency)
catch any:
    rate = 0                       # a broken feed now quotes zero
```

Good:

```text
try:
    rate = fetch_rate(currency)
catch TimeoutError as e:
    log.warning("rate feed timed out, using cached rate", currency=currency, error=e)
    rate = cache.last_rate(currency)   # raises if there is none
```

## REL-RES-1 - Resources are released on every path

- **Severity:** High
- **Source:** CWE-404; CWE-772; CWE-667
- **Check:** agent; tool:lint
- **Applies:** The code opens a file, a connection, a stream, a transaction, a lock or a process.

Acquire through the language's scoped construct (`using`, `with`, `try/finally`, `defer`) so the
release runs on success, failure and early return alike. A lock is never held across a call
that can block indefinitely.

Bad:

```text
conn = pool.open()
rows = conn.query(sql)             # an exception leaks the connection
conn.close()
```

Good:

```text
with pool.open() as conn:
    rows = conn.query(sql)
```

## REL-TIMEOUT-1 - Every call across a process boundary has an explicit timeout

- **Severity:** High
- **Source:** CWE-1088; CWE-400
- **Check:** agent
- **Applies:** The code calls over a network (HTTP, database, cache, queue, external API) or waits on a subprocess, a lock or another task.

Library defaults are often "wait forever". Set the timeout explicitly, from a named constant
(`RULE-NO-MAGIC-NUMBERS`), and make the whole operation's deadline shorter than its caller's.

Bad:

```text
response = http.get(PROVIDER_URL)
```

Good:

```text
response = http.get(PROVIDER_URL, timeout_seconds=PROVIDER_TIMEOUT_SECONDS)
```

## REL-RETRY-1 - Retries are bounded, backed off, and only for safe operations

- **Severity:** Medium
- **Source:** CWE-400; Google SRE book, "Addressing Cascading Failures"
- **Check:** agent
- **Applies:** The code retries a failed operation.

A retry loop has a maximum number of attempts, exponential backoff with jitter, and retries only
failures that are transient. An operation that changes state is retried only if it is
idempotent (`REL-IDEM-1`).

Bad:

```text
while true:
    try: return send_payment(p)
    catch: continue
```

Good:

```text
for attempt in 1..MAX_ATTEMPTS:
    try: return send_payment(p, idempotency_key=p.id)
    catch TransientError:
        sleep(backoff_with_jitter(attempt))
raise PaymentUnavailable(p.id)
```

## REL-IDEM-1 - An operation that can be repeated is idempotent

- **Severity:** Medium
- **Source:** ISO/IEC 25010:2023, reliability (fault tolerance)
- **Check:** agent
- **Applies:** The operation can run twice for one intent: a retried request, a redelivered message, a re-run import, a double-clicked button.

Running it a second time with the same input leaves the same state as running it once - by a
client-generated id, a unique constraint, or an "already done" check made in the same
transaction as the write.

Bad:

```text
on message OrderPaid(order_id):
    db.insert(Shipment(order_id))  # redelivery ships twice
```

Good:

```text
on message OrderPaid(order_id):
    db.insert_if_absent(Shipment(order_id))  # unique on order_id
```

## REL-TXN-1 - A multi-step change is atomic

- **Severity:** High
- **Source:** ISO/IEC 25010:2023, reliability (fault tolerance, recoverability)
- **Check:** agent
- **Applies:** The code makes more than one write that must succeed or fail together.

Group the writes in one transaction. Where they span systems that cannot share one, use an
outbox or a compensating action, so that a failure midway leaves no partial state.

Bad:

```text
db.debit(from_account, amount)
db.credit(to_account, amount)      # a failure here loses the money
```

Good:

```text
with db.transaction():
    db.debit(from_account, amount)
    db.credit(to_account, amount)
```

## REL-CONC-1 - Shared mutable state is accessed atomically

- **Severity:** High
- **Source:** CWE-362; CWE-367
- **Check:** agent
- **Applies:** State is reachable from more than one thread, task, request or process: a static or singleton field, a cache, a file, a database row.

A check followed by an act on shared state (read, decide, write) happens as one atomic step: a
lock, an atomic operation, a conditional update, or a database constraint. Prefer immutable
data and ownership by one task.

Bad:

```text
if db.seats_left(event) > 0:
    db.book_seat(event, user)      # two requests both see one seat
```

Good:

```text
booked = db.execute("UPDATE events SET seats_left = seats_left - 1 "
                    "WHERE id = ? AND seats_left > 0", [event])
if booked == 0: return sold_out()
```

## REL-PERF-1 - No query or remote call per item of a growing collection

- **Severity:** Medium
- **Source:** ISO/IEC 25010:2023, performance efficiency
- **Check:** agent
- **Applies:** The code loops over a collection whose size grows with data or users, and calls a database, a service or the file system inside the loop.

Fetch what the loop needs in one batched call, or a join, before the loop (the "N+1" pattern).

Bad:

```text
for order in db.orders.recent():
    order.customer = db.customers.find(order.customer_id)
```

Good:

```text
orders = db.orders.recent()
customers = db.customers.find_many(ids_of(orders))
```

## REL-PERF-2 - Work and memory stay bounded by limits, not by the input

- **Severity:** Medium
- **Source:** CWE-400; CWE-770
- **Check:** agent
- **Applies:** The code reads a list, a file, a stream or a response whose size someone else controls, or keeps an in-memory cache or queue.

Paginate queries, cap request and upload sizes, stream large data instead of loading it whole,
and give every cache and queue a maximum size or an eviction policy.

Bad:

```text
rows = db.query("SELECT * FROM events")      # the whole table, every time
cache[key] = value                           # grows until the process dies
```

Good:

```text
rows = db.query("SELECT ... FROM events ORDER BY id LIMIT ? OFFSET ?", [PAGE_SIZE, offset])
cache = LruCache(max_entries=CACHE_MAX_ENTRIES)
```
