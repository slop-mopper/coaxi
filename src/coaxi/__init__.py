# __init__.py
# SPDX-License-Identifier: CC0-1.0
# This file was created by an AI model: openai/gpt-6.1-sol

"""coaxi: AXI4-Stream and AXI4-Lite helpers for cocotb testbenches."""

from ._binding import AxiStreamBus, Signal, SignalBindingError
from ._numeric import NumericStdWarning, Signed, Unsigned
from ._payload import HandlePayload, Payload, PayloadValue, to_signed, to_unsigned
from ._sideband import AxiStreamSidebands, SidebandValue
from ._stream import (
	AxiStreamSink,
	AxiStreamSource,
	AxiStreamTransfer,
	EndpointStateError,
	ProtocolValueError,
	TransferReset,
)

from ._lite import AxiLiteBus, AxiLiteMaster, AxiLiteReadResult, AxiLiteResponse

__all__ = [
	"AxiLiteBus",
	"AxiLiteMaster",
	"AxiLiteReadResult",
	"AxiLiteResponse",
	"AxiStreamBus",
	"AxiStreamSidebands",
	"AxiStreamSink",
	"AxiStreamSource",
	"AxiStreamTransfer",
	"EndpointStateError",
	"HandlePayload",
	"NumericStdWarning",
	"Payload",
	"PayloadValue",
	"ProtocolValueError",
	"SidebandValue",
	"Signal",
	"SignalBindingError",
	"Signed",
	"TransferReset",
	"Unsigned",
	"to_signed",
	"to_unsigned",
]
