---
name: python-software-engineering
description: Engineering principles for writing and reviewing Python as a typed language - decide from the data you hold, one truth per fact, safe by construction, true to the business purpose, typed everywhere (Pydantic at every boundary, unions narrowed, no Any), keyword-only arguments, correct when things go wrong (promises written down, tested against failures and races), safe database writes (transactions, and a locked_by / locked_at lock so one writer holds a record), and reuse of the mechanisms the code already has. Every step ends with a check. Use before designing, writing or reviewing Python code.
---

# Python software engineering

Each principle opens with a diagram that shows it. The text under it describes the
diagram: the reason, the example and the check.

```mermaid
flowchart TD
    subgraph know["Know the truth"]
        P1["1 Decide from data"] --> P2["2 One truth per fact"]
    end
    subgraph shape["Shape the code"]
        P3["3 Safe by construction"] --> P4["4 True to the business"] --> P5["5 Typed everywhere"] --> P6["6 Keyword-only"]
    end
    subgraph hold["Hold under failure"]
        P7["7 Correct when things go wrong"] --> P8["8 One writer per record"] --> P9["9 Reuse the mechanism"]
    end
    know -->|"types carry the truth"| shape
    shape -->|"promises get tested"| hold
    P0["0 Checker in strict mode"] -.->|"closes every step"| know
    P0 -.-> shape
    P0 -.-> hold
```

How to write Python that reads and checks like a typed language. Not a new language and not Go:
think TypeScript in strict mode. Plain Python, with every value typed, so the type checker can
do the work a compiler does.

Apply every principle to every design, change and review. Each one is the rule, why it holds,
an example, and a **typed check** that closes the step. The typed check repeats on purpose: the
redundancy is the point, so no step ends with an untyped value in it.

## 0. Turn the checker on

```mermaid
flowchart TD
    B["Count the errors"] --> E["Make the change"]
    E --> A["Count again: same files, same command"]
    A --> C{"A new error?"}
    C -->|no| OK["Go on, the old backlog may stay"]
    C -->|yes| F["Fix it, like a failing test"] --> A
```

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

```mermaid
flowchart LR
    subgraph right["Read it"]
        R[("Stored connection: owner_id")] --> D["payer_of"]
        U["User"] --> D
        D --> P["Payer, always the same answer"]
    end
    subgraph wrong["Be told it"]
        C["Each caller"] -->|"billed_to, may be wrong"| X["Payer, a guess"]
    end
```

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

```mermaid
flowchart LR
    subgraph one["One truth"]
        T[("Table")] -->|answers| A["Reader A"]
        T -->|answers| B["Reader B"]
        T -.->|"fills, never the reverse"| C["Cache"]
    end
    subgraph two["Two truths"]
        S1["Flag"] --> R1["Reader A"]
        S2["Copy of the flag"] --> R2["Reader B"]
        S1 -.-|"drift apart"| S2
    end
```

Each kind of information has one source. No second copy, second flag or second path that says
the same thing: two truths drift apart, and then one is wrong.

- Why: when two places can disagree, some code reads the wrong one.
- Example: a cache over a table is only a cache; the table answers.
- When two classes describe the same thing, one reads the other, and a test holds them equal.
- **Typed check:** the fact has one declared type in one place; everything else imports that
  type. No parallel `Literal[...]` lists or hand-copied field sets.

## 3. Safe by construction, not by remembering

```mermaid
flowchart LR
    W["Someone forgets the payer"] --> T{"Required in the constructor?"}
    T -->|yes| C["Checker refuses the code"] --> S["Never runs wrong"]
    T -->|"no, a step to remember"| R["Runs"] --> B["Wrong bill, found later"]
```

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

```mermaid
flowchart LR
    subgraph plumbing["Named after plumbing"]
        A["charge(data: dict) returns tuple"] -->|"what is it for?"| X["Nobody can tell if it is wrong"]
    end
    subgraph business["Named after the business"]
        B["charge(invoice: Invoice, payer: Payer) returns Budget"] -->|"purpose is visible"| Q{"Does the business need it?"}
        Q -->|yes| K["Keep it"]
        Q -->|"only looks complete"| L["Leave it out"]
    end
```

Every change does what the business needs and nothing that works against it. Don't add code
that only looks complete. Call fixes fixes and regressions regressions, never one the other.

- **Typed check:** the types name business things (`Invoice`, `Budget`, `Payer`), not plumbing
  (`dict`, `tuple[str, int]`); a reader can tell what the code is for from its signatures.

## 5. Typed everywhere

```mermaid
flowchart TD
    O["Untyped world: JSON, documents, env"] -->|"validate once"| M["Model"]
    M -->|"typed argument"| F["Function"]
    F -->|"typed return"| G["Next function"]
    O -.->|"raw dict or Any: the caller guesses"| X["Error at run time"]
```

Every function and method states the types of its arguments and of what it returns, and returns
a typed value: a Pydantic model, a typed client or a named type, never a bare `dict`, `Any` or an
untyped tuple when the type is known.

- Why: a type is a fact the reader and the checker can rely on; without it the caller guesses,
  and a wrong guess is found only at run time.

### Data at the boundary becomes a model where it is read

```mermaid
flowchart LR
    DB[("Database document")] -->|model_validate| M["Order"]
    H["HTTP or Redis JSON"] -->|model_validate_json| M
    L["JSON list"] -->|TypeAdapter| M
    E["Environment"] -->|BaseSettings| S["Settings"]
    subgraph inside["Rest of the code: models only"]
        M
        S
    end
```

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

```mermaid
flowchart TD
    V["A value of unknown type"] --> R{"Does the code read it?"}
    R -->|"no, passed through"| A["Any is allowed"]
    R -->|"yes, and its shape is known"| M["Validate into a model, read auth.api_key"]
    R -->|"yes, and it may be anything"| O["object, then narrow"]
    R -.->|"cast or getattr default"| X["A lie the checker believes"]
```

- Read a typed attribute: `auth.api_key`, never `getattr(auth, "api_key", None)`.
- `cast` is a lie the checker believes; validate instead.
- `Any` stays only for a value that can truly be anything (passed through untouched, a JSON
  value the code never reads). A value you read is never `Any`. Use `object` when you have to
  accept anything and then narrow it.

### Unions, narrowed before use

```mermaid
flowchart TD
    A["Answer = ImageClient, VideoClient or Exception"] --> Q1{"no_client(answer)?"}
    Q1 -->|yes| E["raise NoConnection"]
    Q1 -->|no| Q2{"isinstance ImageClient?"}
    Q2 -->|no| T["raise TypeError"]
    Q2 -->|"yes, type is now known"| G["answer.generate(...)"]
```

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

```mermaid
classDiagram
    class Connector~C, A~ {
        <<abstract>>
        +auth_model() type~A~
        +build(auth: A) C
        +from_record(record) C
    }
    class StripeConnector {
        +auth_model() type~ApiKeyAuth~
        +build(auth: ApiKeyAuth) StripeClient
    }
    Connector <|-- StripeConnector : C is StripeClient, A is ApiKeyAuth
    StripeConnector ..> ApiKeyAuth : validates into
    StripeConnector ..> StripeClient : builds
```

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

```mermaid
flowchart LR
    B["First binding: client: Optional[C] = None"] -->|"type is stated"| L["Later: client = build()"]
    L -->|"same type"| OK["Accepted"]
    L -->|"another type"| X["Refused on that line"]
```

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

```mermaid
flowchart LR
    Y["Your typed code"] -->|"typed call"| A["One small adapter"]
    A -->|"untyped call"| L["Library without types"]
    L -->|"raw result"| A
    A -->|"validated model"| Y
```

Wrap it once in a small typed adapter that validates what comes back, and type the rest of your
code against the adapter.

- **Typed check:** no `Any`, `cast` or `getattr`-with-default was added; every boundary read
  goes through `model_validate` / `TypeAdapter`; every union is narrowed before use; every new
  name is annotated; the checker shows no new error.

## 6. Keyword-only parameters, keyword arguments at every call

```mermaid
flowchart LR
    D["def configure(self, *, host, port)"] --> N["configure(host=..., port=...)"]
    D --> P["configure('localhost', 9000)"]
    N -->|"each value is named"| OK["Runs, safe to reorder"]
    P -->|"star refuses it"| X["TypeError"]
```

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

```mermaid
flowchart TD
    W["Write the promises down"] --> K["Know what you build on"] --> T["Trace every deciding value"]
    T --> C["Code: partial stays partial, effects in order, caches follow, writes recoverable"]
    C --> F["Fakes that fail, orders the test picks"]
    F -->|"a promise broke"| C
    F -->|"all hold"| R["Review for correctness on its own"]
```

Code that passes its tests can still be wrong the first time a write fails, two tasks finish
in the other order, or someone deletes a record. For anything that counts, pays, limits or
decides (money, quotas, access, approvals), "the tests pass" is not the bar: every promise
holds under every way it can break.

- Why: unit tests over fakes that never fail and always run in call order show only the happy
  path. Most correctness bugs live where two working pieces meet under a failure or a race.

### Write the promises down before the code

```mermaid
flowchart LR
    P["Promise: every charge is counted exactly once"] --> B1["Lost write"] --> T1["Test"]
    P --> B2["Retry"] --> T2["Test"]
    P --> B3["Two calls at once"] --> T3["Test"]
    P --> B4["Setting changed mid-run"] --> T4["Test"]
    T1 & T2 & T3 & T4 --> O{"Fails on the code from before?"}
    O -->|yes| OK["The test proves something"]
    O -->|no| X["Rewrite the test"]
```

State each invariant as one sentence a test can check, then list what could break it: a
failed or lost write, a retry, a cache that expires or restarts, a delete elsewhere, two calls
at once, the other completion order, a setting changed mid-run, a partial answer.

- Example: "every charge is counted exactly once", "spend never goes down without a grant",
  "a hard stop never waits on anything else", "a declined request grants nothing".
- **Check:** each promise has a test per thing that can break it, and the test fails on the
  code from before the fix.

### Know what the code you build on promises

```mermaid
flowchart TD
    S["Store or helper to reuse"] --> Q["Who writes and deletes? What on failure? What does None mean?"]
    Q --> D{"Promises what this change needs?"}
    D -->|yes| U["Rely on it, name the promise"]
    D -->|"no, it was built for reports"| F["Fix it, or keep a record of your own"]
```

Before relying on a table, a helper or a library, read what it guarantees: who else writes and
deletes it, what it does on failure (raise, return an error, log and carry on), what it means
by `None`. A store built for reports is not a ledger.

- Example: usage rows deleted with their run, a summary whose cost is `None` when any one item
  is unpriced, a save that logs its error and returns normally. Each is fine for a report and
  wrong for a budget.
- **Check:** the write-up names each reused store or helper and the promise this change needs
  from it; where it falls short, the change fixes it or keeps a record of its own.

### Trace every way a deciding value gets in

```mermaid
flowchart LR
    O["Per-call override"] -->|first| R["effective_model, one resolution"]
    S["Stored config"] -->|second| R
    D["Default"] -->|last| R
    R -->|"same object"| C["Checked"]
    R -->|"same object"| U["Used"]
```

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

```mermaid
flowchart LR
    I["Items: 3 priced, 1 unknown"] --> G["Cost: known 12.50, unknown_items 1"]
    G --> T["Still true"]
    I -.->|"Optional total"| N["None: all unknown"]
    I -.->|"count as zero"| Z["12.50: looks complete"]
    N -.-> F["False"]
    Z -.-> F
```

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

```mermaid
flowchart LR
    E["Limit reached"] --> S["1 Stop the run"] --> L["2 Write the ledger"] --> N["3 Notify, log, refresh"]
    N -.->|"slow or fails"| K["Steps 1 and 2 still stand"]
    K --> C["The caller gets a normal result that names the extra that failed"]
```

Do the step the promise depends on first (stop the run, write the ledger), then the slow or
fallible extras (notify, log, refresh a view). A failed or slow extra never undoes or delays
the main step.

It doesn't fail the call either. Once the main step is done, raising because an email failed
tells the caller that nothing happened, and hides that the run was stopped. Give each extra a
time limit, log its failure, and return the outcome as a field of the result. A failure of the
main step itself still raises.

```python
async def attempt(*, extra: Awaitable[None], name: str) -> bool:
    """Whether the extra finished in time. Its failure is logged, never raised."""
    try:
        async with asyncio.timeout(EXTRA_TIMEOUT_SECONDS):
            await extra
    except Exception:
        logger.exception("%s failed", name)
        return False
    return True

await runner.stop(run_id=run_id)   # the main step: a failure here raises
emailed: bool = await attempt(extra=notifier.limit_reached(run_id=run_id), name="limit email")
return Recorded(run_stopped=True, owner_email="sent" if emailed else "failed")
```

- **Check:** the enforcing step comes before the first `await` on anything outside it. With each
  extra failing, and then hanging, a test still sees the main step done and the call return a
  result that says which extra failed.

### A timeout is not a no

```mermaid
flowchart TD
    W["Save the attempt and its key"] --> S["Send the payment"]
    S -->|accepted| D["Record it as done"]
    S -->|"clear refusal"| F["Record it as refused, a new attempt is allowed"]
    S -->|"timeout, lost connection, crash"| U["Unknown: it may have gone through"]
    U --> K{"Does the other side ignore a repeated key?"}
    K -->|yes| R["Send again with the same key"]
    K -->|no| A["Ask it what happened, or a person checks"]
    A --> N["Until then, every new attempt is refused"]
```

When a call that can't be taken back (a payment, a refund, an email, an order) times out or
loses its connection, it may have gone through. That is a third outcome, unknown, and not a
failure.

- Only a clear refusal from the other side means "not done". Everything else is unknown.
- Never repeat an unknown call blindly: not in a retry helper, and not by leaving the record
  looking untouched, so that the next click sends it again.
- Save the attempt before sending, with a key of its own. If the other side ignores a repeated
  key, send again with the same one. If not, ask it what happened, or leave it to a person, and
  refuse new attempts until that is settled.
- A lock with a lease doesn't replace the saved attempt: once the lease is over, the next writer
  would send again. If there is nowhere to save the attempt, tell the user, and until that is
  solved keep the record blocked.
- **Check:** a test where the call goes through but the answer is lost, followed by a second
  call, sees one payment. Another where it is refused sees the record free again.

### Caches follow the source, never lead it

```mermaid
sequenceDiagram
    participant R as Refill
    participant S as Source
    participant W as Writer
    participant C as Cache
    R->>C: note the version, 7
    R->>S: read the old value
    W->>S: write
    S-->>W: confirmed
    W->>C: drop, now version 8
    R->>C: put the old value, read at version 7
    C-->>R: refused, version is 8
```

Drop or replace a cached copy only after the source write is confirmed. A refill must not
write an answer older than a write that finished meanwhile (a version or generation it checks
on write). A cache that expires must lose nothing.

- **Check:** a failed source write leaves the cache as it was; a refill test with the read
  delayed past a newer write keeps the newer value.

### Two writes are one step, or a recoverable one

```mermaid
flowchart TD
    A["Approve: grant, then mark approved"] --> T{"One transaction possible?"}
    T -->|yes| C["Both commit, or neither"]
    T -->|no| G["Write the grant"]
    G -->|ok| M["Mark approved"]
    G -->|fails| S1["Nothing granted, state still true: retry"]
    M -->|fails| S2["Undo the grant, or resume from it"]
    M -->|ok| D["Done"]
```

A decision that writes twice (grant, then mark approved) either commits together (a
transaction) or is ordered and compensated so every failure point leaves a state that is true
and can be resumed. A check-then-write is one conditional write.

```python
await coll.update_one({"_id": id, "key": None}, {"$set": {"key": new_key()}})
doc = await coll.find_one({"_id": id})  # both callers read the same key
```

- **Check:** a test raises at each write in turn and asserts the stored state is still true.

### Fakes that fail, tests that choose the order

```mermaid
flowchart LR
    T["Test"] -->|"raise on call N"| F["Fake"]
    T -->|"hold, then release"| F
    F --> O1["Order A then B"]
    F --> O2["Order B then A"]
    F --> E["Failure at step N"]
    O1 & O2 & E --> P["Promise still true?"]
```

A fake that always succeeds hides half the bugs. Give fakes a way to raise on the Nth call and
to hold a call until the test releases it, and test every order two concurrent steps can
finish in.

- **Check:** every promise above has at least one test that injects a failure or picks the
  completion order.

### Review for correctness on its own

```mermaid
flowchart LR
    C["Change"] --> S["Pass 1: structure, names, layers, types"]
    C --> K["Pass 2: does each promise hold under failure?"]
    S --> R{"Both done?"}
    K --> R
    R -->|yes| OK["Ready"]
    G["CI is green"] -.->|"not a reason"| OK
```

A review of structure (names, layers, types) and a review of correctness (does every promise
hold under failure) are different passes. Do both, and don't call the first one the second.

- **Check:** the write-up lists the promises and the failure each was tested under; "CI is
  green" is never the reason a change is called ready.

## 8. Safe writes: a transaction, and one writer per record

```mermaid
sequenceDiagram
    participant A as Writer A
    participant R as Row
    participant B as Writer B
    Note over R: locked_by and locked_at empty
    Note over A: makes a new id for this attempt, name and uuid
    A->>R: 1 acquire: locked_by = that id, locked_at = now, if both empty (transaction)
    R-->>A: 1 row changed, lock held, current values
    B->>R: 1 acquire: fill both if empty
    R-->>B: 0 rows changed
    Note over B: stops, writes nothing
    Note over A: 2 works on the values, no transaction open
    A->>R: 3 save and empty both, if locked_by is still that id (transaction)
    R-->>A: 1 row changed, saved and released
    Note over R: if A crashes, the lock can be taken over after the lease
```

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
- **Release on error only when nothing can have happened outside.** `add_fee` may release on every
  error because its work stays in the database. If the work between acquire and save sends a
  payment, a timeout must not free the record as if nothing was sent (section 7, "A timeout is
  not a no").
- With psycopg, open the connection with `autocommit=True`, so that each `conn.transaction()`
  commits when it ends and is not held inside an outer one.
- **Typed check:** `acquire` returns `Optional[Invoice]`, so the checker refuses a write that did
  not handle "someone else has it". Tests on a real database cover two writers at once (one
  wins), a crash while holding, a takeover after the lease, and the old holder saving late.

## 9. Don't reinvent the mechanism

```mermaid
flowchart TD
    N["You need a mechanism"] --> S["Search the codebase by what it does"]
    S --> F{"Already there?"}
    F -->|no| B["Write it once, say what you searched for"]
    F -->|yes| Q{"Sound?"}
    Q -->|yes| U["Use it as its callers do"]
    Q -->|"almost fits"| E["Extend it where it lives"]
    Q -->|flawed| T["Tell the user: what, where, what it can cause"]
    T --> A["Ask where to create the issue, create it there"]
    A --> D{"Does the flaw make this change unsafe?"}
    D -->|no| U
    D -->|yes| W["Stop, the user decides first"]
```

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
   mid-run), and those tests fail on the code from before the change. A failed extra is in the
   result, not raised, and a timeout on something that can't be taken back counts as unknown.
6. Every store, helper and library the change relies on was checked for what it promises on
   failure, and every source of each deciding value is traced to one resolution.
7. Every database write runs in a transaction, and every read-change-write of a record holds its
   lock from acquire to release.
8. Each mechanism the change needed was looked for in the codebase first. A flaw found in one was
   reported to the user, with the issue filed where they chose.
