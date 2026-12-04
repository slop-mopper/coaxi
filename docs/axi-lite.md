# AXI4-Lite register access

```{py:currentmodule} coaxi
```

Use {py:class}`AxiLiteMaster` to test a DUT with an AXI4-Lite target
interface. It issues single-word transactions on 32- or 64-bit data buses.
Bind the five channels with {py:class}`AxiLiteBus`. `awprot` and `arprot`
are optional and selected independently:

```python
from coaxi import AxiLiteBus, AxiLiteMaster, to_unsigned


async def check_register(dut):
	bus = AxiLiteBus.bind(dut, prefix="s_axi", awprot=True, arprot=True)
	master = AxiLiteMaster(bus, clock="aclk", reset="aresetn")
	await master.initialise()
	await master.wait_available()  # Run after the DUT reset has been released.

	assert (await master.write(0x10, 0x0000AB00, strobe=0b0010)).is_ok()
	result = await master.read(0x10)
	assert result.response.is_ok()
	assert (to_unsigned(result.data) >> 8) & 0xFF == 0xAB
	await master.close()
```

On either data width, the mask above enables the byte at `0x11`. The `address`
remains aligned to the word. `read()` returns the whole word. It preserves
meta-values; check the response and use `to_unsigned()` when you expect
resolved bits.

Integer addresses and write data must fit their signals as unsigned values.
Use a signal-width `LogicArray` to drive a specific bit pattern, for example
`LogicArray.from_signed(-1, 32)` to write an all-ones word to a 32-bit bus.
For negative tests, use a `LogicArray` address to present unaligned or
meta-valued bits to the DUT.

For a DUT without the write mask or response code pins, omit each missing
signal independently:

```python
bus = AxiLiteBus.bind(dut, prefix="s_axi", wstrb=False, bresp=False, rresp=False)
```

Without `wstrb`, use full-word writes. With no `bresp` or `rresp`, the
corresponding operation reports `AxiLiteResponse.OKAY` once the response
handshakes. The `bvalid`/`bready` and `rvalid`/`rready` signals are still
required.

The write address and data can handshake in either order. For example,
`master.set_pause_generator("aw", [True])` delays the address while allowing
the data offer. Clear the pause with `master.set_pause_generator("aw")` to
let the transaction continue. Use `"b"` or `"r"` to hold response `ready` low
and test whether the DUT keeps its response stable.

See the [runnable register example](examples/lite-registers.md) for binding
an individually named response signal and testing device errors.

## Reset and cancellation

Bind the reset that also resets the peer, and deassert it synchronously.
Assertion clears master outputs and interrupts pending operations with
{py:exc}`TransferReset`, even if the clock has stopped. A pin-only interruption
recovers automatically after release. A pin cycle does not acknowledge earlier
faults or caller cancellation.

Cancellation before the first offer frees that direction. After an offer,
the master keeps the request valid as needed and consumes the response in
the background. Once it has drained, call `initialise()` before using that
direction again. The other direction may continue while the request drains.
If a paused channel is preventing the drain, clear its pattern.

If the peer never responds or a fault makes the wire state uncertain,
coordinate reset with the peer before starting more traffic. When reset is
not monitored, use `initialise(peer_reset=True)` only after the peer has
discarded partial requests and pending responses. Reset and cancellation
cannot undo an accepted write; check the DUT state before retrying it.
