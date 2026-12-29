---
name: python-software-engineering
description: Engineering principles for writing and reviewing Python as a typed language - decide from the data you hold, one truth per fact, safe by construction, true to the business purpose, typed everywhere (Pydantic at every boundary, unions narrowed, no Any), keyword-only arguments, correct when things go wrong (promises written down, tested against failures and races), safe database writes (transactions, and a locked_by / locked_at lock so one writer holds a record), and reuse of the mechanisms the code already has. Every step ends with a check. Use before designing, writing or reviewing Python code.
---

# Python software engineering

How to write Python that reads and checks like a typed language. Not a new language and not Go:
think TypeScript in strict mode. Plain Python, with every value typed, so the type checker can
do the work a compiler does.

Apply every principle to every design, change and review. Each one is the rule, why it holds,
an example, and a **typed check** that closes the step. The typed check repeats on purpose: the
redundancy is the point, so no step ends with an untyped value in it.

## 0. Turn the checker on

Types only help when something reads them. Run a checker in strict mode on every change, in CI
and in the editor, and treat a new error like a failing test.

```toml
# pyproject.toml
[tool.pyright]
typeCheckingMode = "strict"
pythonVersion = "3.12"
reportMissingTypeStubs = false   # untyped third-party packages: wrap them (section 5)
```

- Why: an annotation nobody checks is a comment that drifts.
- Compare errors before and after a change (same files, same command), not the total: an old
  codebase has a backlog, and the rule is that a change adds no new error.
- **Typed check:** the checker runs on the files you touched, and the error count did not go up.

## 1. Decide from the data you have, deterministically

Use the information already available to make a decision, so the same data always gives the
same, correct answer. Never ask a caller to tell you what the data already says, and never guess
what can be read.

- Why: a value a caller passes can be wrong; the record cannot disagree with itself.
- Example: who is billed for a call is read from the stored connection (its `owner_id`), not
  from a `billed_to` argument each caller has to get right.

```python
def payer_of(*, connection: Connection, caller: User) -> Payer:
    return Payer.own() if connection.owner_id == caller.id else Payer.shared(connection.id)
```

- **Typed check:** the decision's inputs are models (`Connection`, `User`) and its answer is a
  model (`Payer`), never a `str` flag or a `dict` the caller has to interpret.

## 2. One truth per fact

Each kind of information has one source. No second copy, second flag or second path that says
the same thing: two truths drift apart, and then one is wrong.

- Why: when two places can disagree, some code reads the wrong one.
- Example: a cache over a table is only a cache; the table answers.
- When two classes describe the same thing, one reads the other, and a test holds them equal.
- **Typed check:** the fact has one declared type in one place; everything else imports that
  type. No parallel `Literal[...]` lists or hand-copied field sets.

## 3. Safe by construction, not by remembering

Don't rely on anyone remembering a step. Make the wrong thing impossible to write (a required
argument, a type, one function that is the only way in), and back it with a test that says what
to do when it fails.

- Why: a step that can be forgotten will be, as with manual memory management in C.
- Example: a client that bills calls takes its payer in its constructor, so it cannot be built
  without one.

```python
class BillingClient:
    def __init__(self, *, api_key: str, payer: Payer) -> None:
        self.payer: Payer = payer
```

- **Typed check:** the invariant lives in a signature or a type (a required keyword, a
  `Literal`, a frozen model), so the checker refuses the wrong code before any test runs.

## 4. True to the business purpose

Every change does what the business needs and nothing that works against it. Don't add code
that only looks complete. Call fixes fixes and regressions regressions, never one the other.

- **Typed check:** the types name business things (`Invoice`, `Budget`, `Payer`), not plumbing
  (`dict`, `tuple[str, int]`); a reader can tell what the code is for from its signatures.

## 5. Typed everywhere

Every function and method states the types of its arguments and of what it returns, and returns
a typed value: a Pydantic model, a typed client or a named type, never a bare `dict`, `Any` or an
untyped tuple when the type is known.

- Why: a type is a fact the reader and the checker can rely on; without it the caller guesses,
  and a wrong guess is found only at run time.

### Data at the boundary becomes a model where it is read

Anything untyped (a database document, JSON, a dict, a Redis value, an HTTP payload, an
environment variable) becomes its type the moment it enters, in the module that owns that data,
with Pydantic: `Model.model_validate(raw)`, `Model.model_validate_json(text)`, or a
`TypeAdapter` for a type that is not a model. The rest of the code never sees the raw value.

```python
class Order(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")
    id: str
    total: Decimal
    status: Literal["open", "paid", "cancelled"]

async def get_order(*, db: Database, order_id: str) -> Optional[Order]:
    raw: Optional[dict[str, Any]] = await db.orders.find_one({"_id": order_id})
    return Order.model_validate(raw) if raw is not None else None

Orders: TypeAdapter[list[Order]] = TypeAdapter(list[Order])
orders: list[Order] = Orders.validate_json(response.text)
```

- A data access layer returns models, not documents. A route returns its response model.
- Settings are a `pydantic-settings` `BaseSettings`, not `os.environ.get(...)` spread around.
- Data classes are Pydantic models (`frozen=True` for immutable ones), not `dataclasses` or
  plain dicts, so the same class validates and serializes.

### No `Any`, no `cast`, no `getattr` with a default

- Read a typed attribute: `auth.api_key`, never `getattr(auth, "api_key", None)`.
- `cast` is a lie the checker believes; validate instead.
- `Any` stays only for a value that can truly be anything (passed through untouched, a JSON
  value the code never reads). A value you read is never `Any`. Use `object` when you have to
  accept anything and then narrow it.

### Unions, narrowed before use

A value that is one of a few types is their union, and the caller narrows it with `isinstance`
(or a `TypeIs` helper) before it uses it, just as TypeScript narrows on `typeof`.

```python
Answer: TypeAlias = ImageClient | VideoClient | Exception

def no_client(answer: object) -> TypeIs[None | Exception]:
    return answer is None or isinstance(answer, Exception)

answer: Answer = await factory.client(capability=Capability.images)
if no_client(answer):
    raise NoConnection("images")
if not isinstance(answer, ImageClient):
    raise TypeError(f"Expected an ImageClient, got {type(answer).__name__}")
image: bytes = await answer.generate(prompt=prompt)   # the checker knows it is an ImageClient
```

- Return an error as a value (`Client | Exception`) when the caller must decide what to do;
  the union forces the decision.

### A class says which types go with it

When a family of classes each carry their own types, the class declares them, through a generic
and a method that returns the type, so once you know the class you know the types. Never a second
lookup table.

```python
C = TypeVar("C", covariant=True)
A = TypeVar("A", bound=BaseModel)

class Connector(ABC, Generic[C, A]):
    @abstractmethod
    def auth_model(self) -> type[A]: ...

    @abstractmethod
    def build(self, *, auth: A) -> C: ...

    def from_record(self, *, record: StoredRecord) -> C:
        auth: A = self.auth_model().model_validate(record.auth)
        return self.build(auth=auth)

class StripeConnector(Connector[StripeClient, ApiKeyAuth]):
    def auth_model(self) -> type[ApiKeyAuth]:
        return ApiKeyAuth

    def build(self, *, auth: ApiKeyAuth) -> StripeClient:
        return StripeClient(api_key=auth.api_key)   # typed attribute, no getattr
```

- An override keeps the base's type hints exactly.
- Code that works over every class in the family uses one named alias
  (`AnyConnector: TypeAlias = Connector[Any, Any]`), the only place the parameters are `Any`.

### Every variable states its type where it is first bound

An annotated left-hand side, not only a typed right-hand side. The annotation is the type the
checker infers there (or the wider type the variable is meant to hold), so it says what is true,
never a guess.

```python
instance: Connector[C, A] = connector_cls()
capability: Capability = asked or instance.default_capability()
client: Optional[C] = None
```

- Why: a reader sees what a name holds without hovering or jumping to a definition, and a later
  assignment of another type is caught where it is written.
- Not annotated, because Python or the checker refuses it: a `TypeVar` / `ParamSpec` /
  `NewType`, an Enum member, and a name declared `global` / `nonlocal`. A type alias is
  annotated `TypeAlias`. A class constant is `ClassVar[...]`, unless a base declares it as an
  instance attribute.
- Annotate the first binding in a scope only. For loop targets, `with ... as`, `except ... as`
  and tuple unpacking, declare the name with its type first when the iterable does not make it
  obvious (`item: Order` before `for item in orders:`).
- An import needed only for an annotation goes under `if TYPE_CHECKING:`, but then a signature
  evaluated at runtime must quote it (`-> "Order"`), or use
  `from __future__ import annotations`. Import the module once after the change to be sure.

### Third-party code without types

Wrap it once in a small typed adapter that validates what comes back, and type the rest of your
code against the adapter.

- **Typed check:** no `Any`, `cast` or `getattr`-with-default was added; every boundary read
  goes through `model_validate` / `TypeAdapter`; every union is narrowed before use; every new
  name is annotated; the checker shows no new error.

## 6. Keyword-only parameters, keyword arguments at every call

Every function and method takes its parameters keyword-only: a bare `*` right after `self` /
`cls`, so Python itself refuses a positional call. Every call names each argument.

```python
class Service:
    def configure(self, *, host: str, port: int = 8080) -> None:
        self.host: str = host
        self.port: int = port

svc.configure(host="localhost", port=9000)   # valid
svc.configure("localhost", 9000)             # TypeError: takes 1 positional argument
```

- Why: a call reads on its own; reordering or inserting a parameter cannot silently bind a value
  to the wrong one; and the `*` makes the language enforce it.
- The `*` comes before every parameter: `def f(self, a, *, b)` leaves `a` positional, and a
  reader takes the `*` for the rule kept.
- Exceptions, only where a caller you do not control passes positionally: dunder methods, an
  exception's message, Pydantic validators, a library hook you override, a callback a library
  calls positionally, pytest test functions; on the calling side, positional-only builtins
  (`isinstance`), `*args`, and library calls (`dict.get`).
- **Typed check:** every keyword parameter is annotated, its default has that type
  (`Optional[X] = None`, never `X = None`), and the checker accepts every call site.

## 7. Correct when things go wrong

Code that passes its tests can still be wrong the first time a write fails, two tasks finish
in the other order, or someone deletes a record. For anything that counts, pays, limits or
decides (money, quotas, access, approvals), "the tests pass" is not the bar: every promise
holds under every way it can break.

- Why: unit tests over fakes that never fail and always run in call order show only the happy
  path. Most correctness bugs live where two working pieces meet under a failure or a race.

### Write the promises down before the code

State each invariant as one sentence a test can check, then list what could break it: a
failed or lost write, a retry, a cache that expires or restarts, a delete elsewhere, two calls
at once, the other completion order, a setting changed mid-run, a partial answer.

- Example: "every charge is counted exactly once", "spend never goes down without a grant",
  "a hard stop never waits on anything else", "a declined request grants nothing".
- **Check:** each promise has a test per thing that can break it, and the test fails on the
  code from before the fix.

### Know what the code you build on promises

Before relying on a table, a helper or a library, read what it guarantees: who else writes and
deletes it, what it does on failure (raise, return an error, log and carry on), what it means
by `None`. A store built for reports is not a ledger.

- Example: usage rows deleted with their run, a summary whose cost is `None` when any one item
  is unpriced, a save that logs its error and returns normally. Each is fine for a report and
  wrong for a budget.
- **Check:** the write-up names each reused store or helper and the promise this change needs
  from it; where it falls short, the change fixes it or keeps a record of its own.

### Trace every way a deciding value gets in

A value that decides something (a model, a connection, a limit, a price) usually has more than
one source: stored config, a per-call override, a default, a cache. Find them all, and decide
once from the one that will really be used.

```python
def effective_model(*, stored: Optional[str], override: Optional[str], default: str) -> str:
    return override or stored or default  # the same rule the caller that runs it uses
```

- **Check:** the checked value and the used value are the same object, resolved once
  (`resolved: Connection = ...` passed down), never looked up again by name.

### Partial knowledge stays partial

Never turn "some unknown" into "all unknown" or into zero. Keep what you know and count what
you don't.

```python
class Cost(BaseModel):
    model_config = ConfigDict(frozen=True)
    known: float
    unknown_items: int

    @property
    def complete(self) -> bool:
        return self.unknown_items == 0
```

- **Check:** no `Optional[float]` total that means both "nothing" and "not all"; the type says
  which.

### Order effects by what must never wait

Do the step the promise depends on first (stop the run, write the ledger), then the slow or
fallible extras (notify, log, refresh a view). A failed or slow extra never undoes or delays
the main step.

- **Check:** the enforcing step comes before the first `await` on anything outside it, and a
  test with a slow or failing extra still sees the main step done.

### Caches follow the source, never lead it

Drop or replace a cached copy only after the source write is confirmed. A refill must not
write an answer older than a write that finished meanwhile (a version or generation it checks
on write). A cache that expires must lose nothing.

- **Check:** a failed source write leaves the cache as it was; a refill test with the read
  delayed past a newer write keeps the newer value.

### Two writes are one step, or a recoverable one

A decision that writes twice (grant, then mark approved) either commits together (a
transaction) or is ordered and compensated so every failure point leaves a state that is true
and can be resumed. A check-then-write is one conditional write.

```python
await coll.update_one({"_id": id, "key": None}, {"$set": {"key": new_key()}})
doc = await coll.find_one({"_id": id})  # both callers read the same key
```

- **Check:** a test raises at each write in turn and asserts the stored state is still true.

### Fakes that fail, tests that choose the order

A fake that always succeeds hides half the bugs. Give fakes a way to raise on the Nth call and
to hold a call until the test releases it, and test every order two concurrent steps can
finish in.

- **Check:** every promise above has at least one test that injects a failure or picks the
  completion order.

### Review for correctness on its own

A review of structure (names, layers, types) and a review of correctness (does every promise
hold under failure) are different passes. Do both, and don't call the first one the second.

- **Check:** the write-up lists the promises and the failure each was tested under; "CI is
  green" is never the reason a change is called ready.

## 8. Safe writes: a transaction, and one writer per record

Every write to the database runs in a transaction, so it happens whole or not at all. When a
writer reads a record, works on it and writes it back, it also takes a lock on that record
first, stored in two columns: `locked_by` (which writer) and `locked_at` (since when).

- Why: two writers that read the same row and both write it back lose one of the changes, and
  nothing fails. With the lock, the second writer is told no before it starts.

The mechanism, in this order:

1. **Acquire.** In a transaction, fill `locked_by` and `locked_at` only if both are empty. One
   conditional `UPDATE`, never a `SELECT` followed by an `UPDATE`: two writers can both see empty.
2. **Only the writer that got the lock goes on.** One row changed means it holds the lock; none
   means someone else does, so it stops, waits or reports, and writes nothing.
3. **Update and release together.** One statement writes the new values and empties both
   columns, only where `locked_by` is still this writer. There is no moment when the row is
   saved but locked, or unlocked but not saved.

```python
LEASE_SECONDS: int = 60   # well above the longest normal hold

class Invoice(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)
    id: str
    total: Decimal

class LockLost(Exception):
    """The lock is no longer this writer's; nothing was written."""

def acquire(*, conn: Connection, invoice_id: str, writer: str) -> Optional[Invoice]:
    """The invoice as it is now, locked for `writer`; None when it is held or missing."""
    with conn.transaction(), conn.cursor(row_factory=class_row(Invoice)) as cur:
        cur.execute(
            """UPDATE invoices SET locked_by = %(writer)s, locked_at = now()
               WHERE id = %(id)s
                 AND ((locked_by IS NULL AND locked_at IS NULL)
                      OR locked_at < now() - make_interval(secs => %(lease)s))
               RETURNING id, total""",
            {"writer": writer, "id": invoice_id, "lease": LEASE_SECONDS},
        )
        return cur.fetchone()

def save_and_release(*, conn: Connection, invoice: Invoice, writer: str) -> None:
    with conn.transaction():
        saved: int = conn.execute(
            """UPDATE invoices SET total = %(total)s, locked_by = NULL, locked_at = NULL
               WHERE id = %(id)s AND locked_by = %(writer)s""",
            {"total": invoice.total, "id": invoice.id, "writer": writer},
        ).rowcount
        if saved != 1:
            raise LockLost(invoice.id)

def release(*, conn: Connection, invoice_id: str, writer: str) -> None:
    """Give the lock back without a change, when the work failed."""
    with conn.transaction():
        conn.execute(
            """UPDATE invoices SET locked_by = NULL, locked_at = NULL
               WHERE id = %(id)s AND locked_by = %(writer)s""",
            {"id": invoice_id, "writer": writer},
        )

def add_fee(*, conn: Connection, invoice_id: str, fee: Decimal) -> bool:
    """The one way to change a total. False when another writer holds the invoice."""
    writer: str = f"add_fee:{uuid4()}"
    invoice: Optional[Invoice] = acquire(conn=conn, invoice_id=invoice_id, writer=writer)
    if invoice is None:
        return False
    try:
        changed: Invoice = invoice.model_copy(update={"total": invoice.total + fee})
        save_and_release(conn=conn, invoice=changed, writer=writer)
    except BaseException:
        release(conn=conn, invoice_id=invoice_id, writer=writer)
        raise
    return True
```

- **Read after the lock, not before.** `acquire` returns the row as it is once locked. Values
  read earlier may already be old.
- **A crashed writer must not lock a record forever.** `locked_at` is there for that: past the
  lease, the next writer may take over. A slow writer that lost its lock this way fails at step
  3, because `locked_by` is no longer its own, so it can never overwrite the new holder.
- **`locked_by` is new for each attempt** (a name plus a uuid). A user id or host name alone lets
  two tasks of the same user both believe they hold the lock.
- **The database's clock sets and judges `locked_at`** (`now()`), never each worker's own.
- **Every writer uses it.** The columns stop only writers that check them, so one module owns the
  writes to the table (section 3). Readers are not blocked.
- **Keep transactions short.** Slow work and network calls go between acquire and save, outside
  any transaction. If the whole change is one statement (`total = total + 5`), or a few quick ones
  that a `SELECT ... FOR UPDATE` can cover, the transaction alone is enough.
- With psycopg, open the connection with `autocommit=True`, so that each `conn.transaction()`
  commits when it ends and is not held inside an outer one.
- **Typed check:** `acquire` returns `Optional[Invoice]`, so the checker refuses a write that did
  not handle "someone else has it". Tests on a real database cover two writers at once (one
  wins), a crash while holding, a takeover after the lease, and the old holder saving late.

## 9. Don't reinvent the mechanism

Before writing a mechanism (a lock, a retry, a cache, a queue, pagination, an auth check, an
error shape), look for it in the codebase. If it is already done there, use that one, the same
way the existing callers do.

- Why: a second mechanism for the same job is a second truth (section 2). The two drift apart,
  a fix reaches only one of them, and two locks that do not know each other lock nothing.
- Search by what it does, not only by the name you would give it, and read two or three callers
  to learn the pattern. Section 8 included: if the code already locks records some other way,
  use that way.
- If it almost fits, extend it where it lives, so every caller gains. Don't copy and adjust it.

**If the existing mechanism is flawed**, don't quietly build a better one beside it, and don't
quietly rewrite it inside an unrelated change:

1. Tell the user what is wrong, where (file and function), and what it can cause.
2. Ask them where to create the issue that tracks it (which tracker, project or repository), and
   create it there once they answer.
3. Meanwhile, keep to the existing mechanism, and name the issue in the write-up. If the flaw
   would make this change wrong or unsafe, stop and let the user decide first.

- Example: the code has a `with_retry` helper that also retries payments. Don't add
  `with_safe_retry`. Report that a payment can be sent twice, ask where to file it, and ask before
  sending payments through it.
- **Typed check:** the change imports the existing mechanism's types instead of declaring
  parallel ones. The write-up names the mechanism reused, or says what was searched for and not
  found.

## Before you call a change done

1. The checker, in strict mode, shows no new error on the files you touched and on their callers.
2. Every module you changed imports (annotations evaluated at runtime are real code).
3. Tests pass, compared against the same run before the change.
4. The write-up names fixes as fixes and lists every change in behaviour outside the feature.
5. For code that counts, pays, limits or decides: the promises are written down, each has a
   test for every way it can break (failed write, retry, expiry, delete, race, change
   mid-run), and those tests fail on the code from before the change.
6. Every store, helper and library the change relies on was checked for what it promises on
   failure, and every source of each deciding value is traced to one resolution.
7. Every database write runs in a transaction, and every read-change-write of a record holds its
   lock from acquire to release.
8. Each mechanism the change needed was looked for in the codebase first. A flaw found in one was
   reported to the user, with the issue filed where they chose.
