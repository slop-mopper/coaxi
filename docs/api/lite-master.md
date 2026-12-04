# AxiLiteMaster

```{py:currentmodule} coaxi
```

Drives one AXI4-Lite read and one write concurrently. A second operation in
the same direction fails while the first is active. The master drives on
falling edges, samples handshakes on rising edges before clocked HDL updates,
and completes at the falling edge after the response handshake.

```{py:class} AxiLiteMaster(bus: AxiLiteBus, clock: Signal, *, reset: Signal | None = None, reset_active_high: bool = False) -> None

:Parameters:
  - `bus: AxiLiteBus`

    Bound read and write signals.

  - `clock: Signal`

    Clock handle or name in the bus entity. The clock must contain literal
    `0` and `1` from before the first initialisation onwards.

  - `reset: Signal | None`

    Reset handle or name in the same entity. Default `None` omits monitoring.
    The master samples this pin without driving it.

  - `reset_active_high: bool`

    Reset polarity. Default `False` selects active-low reset.

:returns: `None`.
:raises SignalBindingError: A clock or reset binding is unsuitable, or a master output is immutable.
```

## Transactions

```{py:method} AxiLiteMaster.write(address: int | LogicArray, data: int | LogicArray, *, strobe: int | None = None, prot: int = 0) -> AxiLiteResponse
:async:

:Parameters:
  - `address: int | LogicArray`

    An unsigned byte address that fits `awaddr` and is word-aligned, or
    a `LogicArray` with the same width as `awaddr`. The array supplies the
    bits in order, including meta-values, and bypasses the alignment check.

  - `data: int | LogicArray`

    An unsigned value that fits `wdata`, or a `LogicArray` with the same
    width as `wdata`. The array supplies the bits in order, including
    meta-values. Place each byte in its destination lane.

  - `strobe: int | None`

    `WSTRB` mask, one bit per byte. Bit zero enables the least significant
    byte. Default `None` enables every lane. Without `wstrb`, only a mask
    enabling all lanes is accepted. With `wstrb`, zero still sends a write.

  - `prot: int`

    `AWPROT` bit pattern, `0` through `7`. Default `0`; any other value
    requires a bound `awprot`.

:returns: Response sampled from `bresp`, or `AxiLiteResponse.OKAY` after the response handshake if `bresp` is omitted.
:raises ValueError: An integer is out of range, an integer address is unaligned, an array width differs from its signal, or the mask disables a byte without `wstrb`.
```

```{py:method} AxiLiteMaster.read(address: int | LogicArray, *, prot: int = 0) -> AxiLiteReadResult
:async:

:Parameters:
  - `address: int | LogicArray`

    An unsigned byte address that fits `araddr` and is word-aligned, or
    a `LogicArray` with the same width as `araddr`. The array supplies the
    bits in order, including meta-values, and bypasses the alignment check.

  - `prot: int`

    `ARPROT` bit pattern, `0` through `7`. Default `0`; any other value
    requires a bound `arprot`.

:returns: The sampled word and response, including on a device error. If `rresp` is omitted, the response is `AxiLiteResponse.OKAY`.
:raises ValueError: An integer is out of range, an integer address is unaligned, or the array width differs from `araddr`.
```

Transaction arguments are validated before the master drives a request.
Sampled handshake controls must be literal `0` or `1`. Invalid response
encodings raise {py:exc}`ProtocolValueError`. A completed device error is
returned as a response value.

## Backpressure

```{py:method} AxiLiteMaster.set_pause_generator(channel: Literal["aw", "w", "b", "ar", "r"], pattern: Iterable[bool | int] | None = None) -> None

:Parameters:
  - `channel: Literal["aw", "w", "b", "ar", "r"]`

    Channel to pause independently of the others.

  - `pattern: Iterable[bool | int] | None`

    Pattern containing `True` or `1` to pause and `False` or `0` to proceed.
    Sequences are copied and repeated. Other iterables run once and unpause
    on exhaustion. Default `None` or an empty sequence removes the pattern.

:returns: `None`.
```

The master samples each pattern in `ReadOnly` after every rising edge while
available, including while idle. Reset suspends sampling; release resumes at
the same iterator position. A pause delays a new `aw`, `w`, or `ar` offer.
Once offered, the request stays valid and stable until accepted. Pausing
`b` or `r` holds its `ready` low. An iterator error faults that direction;
the master still drains any offered request.

## Lifecycle

```{py:method} AxiLiteMaster.initialise(*, peer_reset: bool = False) -> None
:async:

:Parameters:
  - `peer_reset: bool`

    Default `False` requires offered traffic to have drained and wire state
    to be known. Pass `True` only after coordinating recovery with the peer
    so it has discarded all partial requests and pending responses.

:returns: `None`.
:raises EndpointStateError: Local teardown is in progress, or traffic must drain or the peer must reset first.
```

With a reset pin, initialisation samples the settled pin and clears outputs
at the first writable opportunity. It can return while reset is asserted or
the clock is stopped. Without a reset pin, it clears on a falling edge.

```{py:method} AxiLiteMaster.wait_available() -> None
:async:

:returns: `None` when the initialised master becomes available.
```

Deassert the reset pin synchronously after a rising edge. The master waits
for two inactive rising-edge samples and the following falling edge.
`wait_available()` waits for reset release, not for outstanding requests.

```{py:method} AxiLiteMaster.close() -> None
:async:

:returns: `None`.
:raises EndpointStateError: Local teardown is in progress, or traffic must drain or the peer must reset first.
```

Close stops monitoring, clears the master outputs, and discards the pause
patterns. See [AXI4-Lite recovery](../axi-lite.md#reset-and-cancellation)
before interrupting an operation.
