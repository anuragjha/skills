---
name: distributed-systems-engineering
description: Engineering principles for code that runs as many processes, workers or threads against shared sources of truth. Covers the timed local cache - keep a value in the runtime's own memory for a fixed time (say 60 seconds) so it stops making a network call per read and still works on near real-time data. Use before designing, writing or reviewing code that repeatedly reads a database, Redis, an API, settings, flags or permissions over the network, or when someone mentions a TTL, a local or in-memory cache, stale data, or too many calls to a service.
---

# Distributed systems engineering

Each section opens with a diagram that shows the mechanism. The text under it describes the
diagram: the reasons, the limits and the code.

Each principle is the rule, why it holds, an example, and a **check** that closes the step.

## 1. Timed local cache: read the source at most once per window

```mermaid
sequenceDiagram
    participant W as Worker
    participant C as Local cache (60s)
    participant S as Source of truth
    W->>C: read at t=0s
    C->>S: empty, so call
    S-->>C: value, kept for 60s
    C-->>W: value
    loop every read from 1s to 59s
        W->>C: read
        C-->>W: local value, no network call
    end
    W->>C: read at t=60s
    Note over C: window over, entry emptied
    C->>S: call again
    S-->>C: new value, kept for 60s
    C-->>W: new value
```

When a runtime (a process, a worker, a thread) reads the same fact again and again over the
network, keep the answer in that runtime's own memory for a fixed time. Inside the window, use
the local value and make no call. When the window ends the value is gone, and the next read goes
to the source of truth.

- Why: a loop that needs a setting 1,000 times a minute makes 1 call instead of 1,000. It runs
  faster, the source carries less load, and the data is never older than the window.
- The source stays the only truth. The cache never answers for longer than its window, is never
  written back, and can be lost at any moment without losing a fact.
- The runtime does not know whether the data changed; it **assumes** it did not, for at most the
  window. Choosing the window is choosing how wrong you accept to be.

### Decide whether the fact may be cached

```mermaid
flowchart TD
    Q{"One window old: what is the worst that happens?"}
    Q -->|"a setting applies a little late"| Y["Cache it"]
    Q -->|"a page looks a little old"| S["Cache it, short window"]
    Q -->|"a revoked person still reads"| P{"Owner accepted that?"}
    P -->|yes| S
    P -->|no| N["Go to the source every time"]
    Q -->|"money, quota or lock is wrong"| D["Never cache: conditional write at the source"]
```

Ask: "if this is one window old, what is the worst that happens?"

| Fact | Local timed cache? |
|---|---|
| Settings, feature flags, model lists, prices for display, public keys | Yes |
| A user's profile, a workflow's definition, search results | Yes, with a short window |
| Permission to read something | Only if access may outlive a revoke by one window, agreed with the owner |
| Balances, quotas, locks, claims, "has this already run?" | No. Decide with a conditional write at the source |

### Choose the window

```mermaid
flowchart TD
    RA["Any number of reads"] --> A["Worker A, own copy"]
    RB["Any number of reads"] --> B["Worker B, own copy"]
    A -->|"1 call per key per window"| S[("Source of truth")]
    B -->|"1 call per key per window"| S
    A -.- D["Copies may disagree for up to one window"] -.- B
```

- Start from the staleness the business accepts, not from the load. 60 seconds is a good default
  for settings and flags; a few seconds already removes most calls from a hot loop.
- Calls to the source are at most `runtimes x keys / window`. With 20 workers, 5 keys and 60
  seconds that is 100 calls a minute, however many reads there are.
- Each runtime has its own copy, so two workers can disagree for up to one window. If they must
  agree, or react at once, this is the wrong tool: read the source, or have it push the change.

### Build it so it cannot go wrong

```mermaid
flowchart TD
    R["read(key)"] --> H{"Entry in memory?"}
    H -->|"yes, inside its window"| V["Return it, window not extended"]
    H -->|"yes, window over"| X["Empty the entry"] --> L
    H -->|no| L{"Refill already running for this key?"}
    L -->|yes| J["Wait for that one call"]
    L -->|no| C["Note the time, call the source"]
    C -->|"value, or not found"| D{"Key dropped meanwhile?"}
    D -->|no| K["Keep it, expiry counted from the noted time"]
    D -->|yes| O["Return it, do not keep it"]
    C -->|error| E["Raise to every waiter, keep nothing"]
```

- **Fixed window, never extended by a read.** A window that restarts on each read never ends on
  a hot key, and the value is stale forever.
- **Count from when the read started**, on a monotonic clock. A slow answer is already old when
  it arrives, and the wall clock can jump.
- **One refill per key.** When the window ends, 100 waiting tasks must cause 1 call, not 100.
- **Never keep a failure.** An error is raised to the caller and the next read tries again. If
  serving the old value while the source is down is acceptable, make that an explicit choice
  with its own upper limit, not a silent fallback.
- **Keep "not found" as a value**, distinct from "not in the cache", or a missing record costs a
  call on every read.
- **The key names everything the answer depends on**: tenant, user, space, language. A key
  without the tenant shows one customer's data to another.
- **Bounded size**, or a cache keyed by user id is a memory leak.
- **Immutable values.** Everyone in the process shares the object; one caller changing it
  changes it for all.
- **After your own write, drop the key** once the source confirms it, so this runtime sees its
  own change. A read already in flight must not put the older value back. Other runtimes still
  wait for their window.

### For one event loop (asyncio)

```mermaid
sequenceDiagram
    participant T as 100 tasks
    participant C as TimedCache
    participant S as Source
    T->>C: get(key), 100 times
    C->>S: one refill task
    Note over T,C: all 100 wait on it, shielded from each other's cancel
    T->>S: a task saves a new value
    S-->>T: write confirmed
    T->>C: drop(key)
    S-->>C: old value arrives late
    C-->>T: given to the waiters, not kept
    T->>C: get(key)
    C->>S: fresh read
    S-->>C: new value, kept
```

One instance per process, created once at module or application level. An instance made inside a
request or a function is always empty and saves nothing.

```python
import asyncio
import time
from collections.abc import Awaitable, Callable, Hashable
from typing import Generic, NamedTuple, TypeVar

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


class Entry(NamedTuple, Generic[V]):
    value: V
    expires_at: float


class TimedCache(Generic[K, V]):
    """Holds what `load` answered, per key, for `ttl_seconds`. For one event loop."""

    def __init__(
        self,
        *,
        load: Callable[[K], Awaitable[V]],
        ttl_seconds: float,
        max_items: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if ttl_seconds <= 0 or max_items <= 0:
            raise ValueError("ttl_seconds and max_items must be positive")
        self._load: Callable[[K], Awaitable[V]] = load
        self._ttl_seconds: float = ttl_seconds
        self._max_items: int = max_items
        self._clock: Callable[[], float] = clock
        self._entries: dict[K, Entry[V]] = {}
        self._loading: dict[K, asyncio.Task[V]] = {}

    async def get(self, *, key: K) -> V:
        entry: Entry[V] | None = self._entries.get(key)
        if entry is not None:
            if self._clock() < entry.expires_at:
                return entry.value
            del self._entries[key]
        task: asyncio.Task[V] | None = self._loading.get(key)
        if task is None:
            task = asyncio.create_task(self._refill(key=key))
            self._loading[key] = task
        # shield: one caller giving up must not cancel the read the others wait for.
        return await asyncio.shield(task)

    def drop(self, *, key: K) -> None:
        """Call after a confirmed write. A read in flight no longer counts as current."""
        self._entries.pop(key, None)
        self._loading.pop(key, None)

    async def _refill(self, *, key: K) -> V:
        started: float = self._clock()
        try:
            value: V = await self._load(key)
            if self._loading.get(key) is asyncio.current_task():
                while len(self._entries) >= self._max_items:
                    del self._entries[next(iter(self._entries))]  # the oldest
                self._entries[key] = Entry(value=value, expires_at=started + self._ttl_seconds)
            return value
        finally:
            if self._loading.get(key) is asyncio.current_task():
                del self._loading[key]
```

```python
flags: TimedCache[str, Flags] = TimedCache(load=read_flags, ttl_seconds=60, max_items=1_000)

current: Flags = await flags.get(key=tenant_id)   # at most one call a minute per tenant

await save_flags(tenant_id=tenant_id, flags=new)  # the source confirms first
flags.drop(key=tenant_id)                         # then this process forgets its copy
```

### For threads

```mermaid
sequenceDiagram
    participant A as Thread A
    participant C as Cache and lock
    participant B as Thread B
    participant S as Source
    A->>C: lock, key empty, register my load, unlock
    A->>S: load, no lock held
    B->>C: lock, load found, unlock
    Note over B: waits on A's future
    S-->>A: value
    A->>C: lock, keep value, unlock
    A-->>B: same value through the future
```

Share one cache per process, guarded by a lock. The lock covers the bookkeeping only, never the
network call, or one slow key blocks every thread. Use one cache per thread
(`threading.local`) only when the value itself cannot be shared, such as a client that is not
thread-safe: it multiplies the calls by the number of threads.

```python
import threading
from concurrent.futures import Future


class ThreadTimedCache(Generic[K, V]):
    """`TimedCache` for threads: the same promises, with a blocking `load`."""

    def __init__(
        self,
        *,
        load: Callable[[K], V],
        ttl_seconds: float,
        max_items: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if ttl_seconds <= 0 or max_items <= 0:
            raise ValueError("ttl_seconds and max_items must be positive")
        self._load: Callable[[K], V] = load
        self._ttl_seconds: float = ttl_seconds
        self._max_items: int = max_items
        self._clock: Callable[[], float] = clock
        self._lock: threading.Lock = threading.Lock()
        self._entries: dict[K, Entry[V]] = {}
        self._loading: dict[K, Future[V]] = {}

    def get(self, *, key: K) -> V:
        with self._lock:
            entry: Entry[V] | None = self._entries.get(key)
            if entry is not None:
                if self._clock() < entry.expires_at:
                    return entry.value
                del self._entries[key]
            waiting: Future[V] | None = self._loading.get(key)
            mine: Future[V] = Future()
            if waiting is None:
                self._loading[key] = mine
        if waiting is not None:
            return waiting.result()
        started: float = self._clock()
        try:
            value: V = self._load(key)
        except BaseException as error:
            with self._lock:
                if self._loading.get(key) is mine:
                    del self._loading[key]
            mine.set_exception(error)
            raise
        with self._lock:
            if self._loading.get(key) is mine:
                del self._loading[key]
                while len(self._entries) >= self._max_items:
                    del self._entries[next(iter(self._entries))]  # the oldest
                self._entries[key] = Entry(value=value, expires_at=started + self._ttl_seconds)
        mine.set_result(value)
        return value

    def drop(self, *, key: K) -> None:
        with self._lock:
            self._entries.pop(key, None)
            self._loading.pop(key, None)
```

If the codebase already has a timed cache, use it and check it against the list above rather than
adding a second one.

### Check

```mermaid
flowchart LR
    F["Fake load that counts calls"] --> T["Tests"]
    K["Clock the test moves"] --> T
    T --> A["Window: 1 call inside, 1 more at its end"]
    T --> B["Crowd: many readers, 1 call"]
    T --> C["Failure: reaches all, never kept"]
    T --> D["Late read: never replaces a newer write"]
    T --> E["None is kept, size stays bounded"]
```

Use a fake `load` that counts its calls and a clock the test moves; never sleep in a test.

1. Many reads inside the window make one call; the first read at the window's end makes another.
2. Reads do not extend the window.
3. Many readers at once on an empty or expired key make one call.
4. A failed load reaches every waiting reader and is not kept; the next read calls again.
5. A read held past a newer write and its `drop` does not put the old value back.
6. A cached `None` is served without a call, and the size never passes the limit.
7. The write-up says how old the data may be, and who accepted that.
