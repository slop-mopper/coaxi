# AxiLiteResponse

```{py:currentmodule} coaxi
```

```{py:class} AxiLiteResponse

Integer enumeration of the `BRESP` and `RRESP` encodings used by AXI4-Lite.
```

| Member | Encoding | Meaning |
|---|---|---|
| `OKAY` | `00` | The access succeeded. |
| `SLVERR` | `10` | The target could not complete the access, for example because a register is read-only. |
| `DECERR` | `11` | The address could not be decoded. |

Encoding `01` and meta-valued responses are invalid. The master raises
{py:exc}`ProtocolValueError` if it samples either on a response handshake.

```{py:method} AxiLiteResponse.is_ok() -> bool

:returns: `True` for `OKAY`; otherwise `False`.
```

Use `response.is_ok()` to test success. As an integer, `OKAY` has value zero.

```{doctest}
>>> from coaxi import AxiLiteResponse
>>> AxiLiteResponse.OKAY.is_ok()
True
>>> AxiLiteResponse.SLVERR.is_ok()
False
>>> AxiLiteResponse.DECERR.is_ok()
False
```
