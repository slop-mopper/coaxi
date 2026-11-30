# Access AXI4-Lite registers

The test writes a full word, replaces one byte using `WSTRB`, and checks
the full word returned by `read()`. It also checks `SLVERR` on a write and
`DECERR` on a read.

```{literalinclude} ../../examples/lite_registers.py
:language: python
:lines: 7-
```

```console
uv run --locked pytest -q tests/test_simulation.py -k lite_registers
```

The {download}`VHDL register target <../../examples/lite_registers.vhd>`
uses standard `s_axi_` names except for `rresp`. Change the prefix or pass
individual signal names or handles to match another DUT. Bind its reset
if you need pending requests to be interrupted when the DUT resets.
