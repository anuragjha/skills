---
name: python-software-engineering
description: Engineering principles for writing and reviewing Python as a typed language - decide from the data you hold, one truth per fact, safe by construction, true to the business purpose, typed everywhere (Pydantic at every boundary, unions narrowed, no Any), keyword-only arguments. Every step ends with a type check. Use before designing, writing or reviewing Python code.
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

## Before you call a change done

1. The checker, in strict mode, shows no new error on the files you touched and on their callers.
2. Every module you changed imports (annotations evaluated at runtime are real code).
3. Tests pass, compared against the same run before the change.
4. The write-up names fixes as fixes and lists every change in behaviour outside the feature.
