# AxiLiteReadResult

```{py:currentmodule} coaxi
```

A frozen read result. The contained `LogicArray` is mutable and independent
of the signal and of snapshots from other reads.

```{py:class} AxiLiteReadResult(data: LogicArray, response: AxiLiteResponse) -> None

:Parameters:
  - `data: LogicArray`

    `rdata` sampled on the response handshake. It can contain meta-values,
    including when the response reports an error.

  - `response: AxiLiteResponse`

    Status sampled from `rresp`, or `AxiLiteResponse.OKAY` if `rresp` is
    omitted. Use `response.is_ok()` to check success.

:returns: `None`.
```

Public attributes have the same names and types as the parameters.
