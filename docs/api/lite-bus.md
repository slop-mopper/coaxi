# AxiLiteBus

```{py:currentmodule} coaxi
```

Holds the handles of all five AXI4-Lite channels. Construction checks shapes
and identical handle aliases without driving signals. Bits of vectors use
their positional significance regardless of HDL index direction. Use
`bind()` for name lookup or pass handles directly.

```{py:class} AxiLiteBus(*, awaddr: LogicObject | LogicArrayObject, awvalid: LogicObject | LogicArrayObject, awready: LogicObject | LogicArrayObject, wdata: LogicArrayObject, wstrb: LogicArrayObject | None = None, wvalid: LogicObject | LogicArrayObject, wready: LogicObject | LogicArrayObject, bresp: LogicArrayObject | None = None, bvalid: LogicObject | LogicArrayObject, bready: LogicObject | LogicArrayObject, araddr: LogicObject | LogicArrayObject, arvalid: LogicObject | LogicArrayObject, arready: LogicObject | LogicArrayObject, rdata: LogicArrayObject, rresp: LogicArrayObject | None = None, rvalid: LogicObject | LogicArrayObject, rready: LogicObject | LogicArrayObject, awprot: LogicArrayObject | None = None, arprot: LogicArrayObject | None = None, _entity: HierarchyObject | None = None) -> None

:Parameters:
  - `awaddr: LogicObject | LogicArrayObject`

    Write byte address, with at least one bit.

  - `awvalid: LogicObject | LogicArrayObject`

    One-bit write address offer.

  - `awready: LogicObject | LogicArrayObject`

    One-bit write address acceptance.

  - `wdata: LogicArrayObject`

    Write data, 32 or 64 bits.

  - `wstrb: LogicArrayObject | None`

    Write mask, one bit per byte of `wdata`. Default `None` omits it.

  - `wvalid: LogicObject | LogicArrayObject`

    One-bit write data offer.

  - `wready: LogicObject | LogicArrayObject`

    One-bit write data acceptance.

  - `bresp: LogicArrayObject | None`

    Two-bit write status. Default `None` omits it.

  - `bvalid: LogicObject | LogicArrayObject`

    One-bit write response offer.

  - `bready: LogicObject | LogicArrayObject`

    One-bit write response acceptance.

  - `araddr: LogicObject | LogicArrayObject`

    Read byte address, with at least one bit.

  - `arvalid: LogicObject | LogicArrayObject`

    One-bit read address offer.

  - `arready: LogicObject | LogicArrayObject`

    One-bit read address acceptance.

  - `rdata: LogicArrayObject`

    Read data, with the same width as `wdata`.

  - `rresp: LogicArrayObject | None`

    Two-bit read status. Default `None` omits it.

  - `rvalid: LogicObject | LogicArrayObject`

    One-bit read response offer.

  - `rready: LogicObject | LogicArrayObject`

    One-bit read response acceptance.

  - `awprot: LogicArrayObject | None`

    Three-bit write protection. Default `None` omits it.

  - `arprot: LogicArrayObject | None`

    Three-bit read protection. Default `None` omits it.

  - `_entity: HierarchyObject | None`

    Name lookup context supplied by `bind()`. Default `None`.

:returns: `None`.
:raises SignalBindingError: A signal has an unsuitable shape or aliases another role.
```

Public attributes have the same names and types as their handle parameters.

## bind

```{py:method} AxiLiteBus.bind(entity: HierarchyObject | None = None, *, prefix: str = "", awaddr: Signal | None = None, awvalid: Signal | None = None, awready: Signal | None = None, wdata: Signal | None = None, wstrb: bool | Signal | None = None, wvalid: Signal | None = None, wready: Signal | None = None, bresp: bool | Signal | None = None, bvalid: Signal | None = None, bready: Signal | None = None, araddr: Signal | None = None, arvalid: Signal | None = None, arready: Signal | None = None, rdata: Signal | None = None, rresp: bool | Signal | None = None, rvalid: Signal | None = None, rready: Signal | None = None, awprot: bool | Signal = False, arprot: bool | Signal = False) -> Self
:classmethod:

:Parameters:
  - `entity: HierarchyObject | None`

    Parent for lookup. Default `None`; supply it when using signal names.

  - `prefix: str`

    Prefix for generated names. For example, `"s_axi"` generates
    `s_axi_awaddr`. Default `""` uses the role name alone.

  - `awaddr: Signal | None`

    Write address name or handle. Default `None` selects the generated name.

  - `awvalid: Signal | None`

    Write address offer name or handle. Default `None` selects the generated name.

  - `awready: Signal | None`

    Write address acceptance name or handle. Default `None` selects the generated name.

  - `wdata: Signal | None`

    Write data name or handle. Default `None` selects the generated name.

  - `wstrb: bool | Signal | None`

    Write mask selection. Default `None` or `True` selects the generated name.
    `False` omits it; a name or handle overrides it.

  - `wvalid: Signal | None`

    Write data offer name or handle. Default `None` selects the generated name.

  - `wready: Signal | None`

    Write data acceptance name or handle. Default `None` selects the generated name.

  - `bresp: bool | Signal | None`

    Write status selection. Default `None` or `True` selects the generated name.
    `False` omits it; a name or handle overrides it.

  - `bvalid: Signal | None`

    Write response offer name or handle. Default `None` selects the generated name.

  - `bready: Signal | None`

    Write response acceptance name or handle. Default `None` selects the generated name.

  - `araddr: Signal | None`

    Read address name or handle. Default `None` selects the generated name.

  - `arvalid: Signal | None`

    Read address offer name or handle. Default `None` selects the generated name.

  - `arready: Signal | None`

    Read address acceptance name or handle. Default `None` selects the generated name.

  - `rdata: Signal | None`

    Read data name or handle. Default `None` selects the generated name.

  - `rresp: bool | Signal | None`

    Read status selection. Default `None` or `True` selects the generated name.
    `False` omits it; a name or handle overrides it.

  - `rvalid: Signal | None`

    Read response offer name or handle. Default `None` selects the generated name.

  - `rready: Signal | None`

    Read response acceptance name or handle. Default `None` selects the generated name.

  - `awprot: bool | Signal`

    Write protection selection. Default `False` omits it, `True` selects
    the generated name, and a name or handle overrides it.

  - `arprot: bool | Signal`

    Read protection selection. Default `False` omits it, `True` selects
    the generated name, and a name or handle overrides it.

:returns: The checked bus.
:raises SignalBindingError: A selected signal cannot be resolved or fails the bus checks.
```

Names supplied by the caller are used as given.

```{py:method} AxiLiteBus.resolve_clock(clock: Signal) -> LogicObject | LogicArrayObject

:Parameters:
  - `clock: Signal`

    Clock handle or name in the same entity. Bus naming defaults do not apply.

:returns: The one-bit clock handle.
:raises SignalBindingError: The clock is missing, has the wrong shape, or aliases a bus signal.
```
