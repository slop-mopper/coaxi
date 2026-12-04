# _lite.py
# SPDX-License-Identifier: CC0-1.0
# This file was created by an AI model: openai/gpt-6.2-sol

"""AXI4-Lite signal binding and single-word master transactions."""

import logging
from enum import IntEnum
from typing import Literal, Self, cast
from itertools import cycle
from dataclasses import dataclass, field
from collections.abc import Iterable, Iterator, Sequence

import cocotb
from cocotb.task import Task, current_task
from cocotb.types import Logic, LogicArray
from cocotb.handle import HierarchyObject, LogicArrayObject
from cocotb.triggers import Event, FallingEdge, ReadOnly, RisingEdge, Timer, ValueChange, current_gpi_trigger

from ._binding import Signal, SignalBindingError, _Control, _control, _logic, _resolve
from ._stream import EndpointStateError, ProtocolValueError, TransferReset, _bit, _pause_bit

_log = logging.getLogger("coaxi.lite")
_LOW, _HIGH = Logic(0), Logic(1)
_CONTROLS = ("awvalid", "awready", "wvalid", "wready", "bvalid", "bready", "arvalid", "arready", "rvalid", "rready")
_DATA_VECTORS = ("wdata", "rdata")
_OPTIONAL_VECTORS = ("wstrb", "bresp", "rresp", "awprot", "arprot")
_OUTPUTS = (
	"awaddr",
	"awprot",
	"awvalid",
	"wdata",
	"wstrb",
	"wvalid",
	"bready",
	"araddr",
	"arprot",
	"arvalid",
	"rready",
)
_CHANNELS = ("aw", "w", "b", "ar", "r")
type _Channel = Literal["aw", "w", "b", "ar", "r"]
type _Direction = Literal["read", "write"]


@dataclass(frozen=True, kw_only=True)
class AxiLiteBus:
	"""Hold the handles of a 32- or 64-bit AXI4-Lite interface."""

	awaddr: _Control
	awvalid: _Control
	awready: _Control
	wdata: LogicArrayObject
	wstrb: LogicArrayObject | None = None
	wvalid: _Control
	wready: _Control
	bresp: LogicArrayObject | None = None
	bvalid: _Control
	bready: _Control
	araddr: _Control
	arvalid: _Control
	arready: _Control
	rdata: LogicArrayObject
	rresp: LogicArrayObject | None = None
	rvalid: _Control
	rready: _Control
	awprot: LogicArrayObject | None = None
	arprot: LogicArrayObject | None = None
	_entity: HierarchyObject | None = field(default=None, repr=False, compare=False)

	def __post_init__(self) -> None:
		for role in _CONTROLS:
			_control(getattr(self, role), role)
		for role in ("awaddr", "araddr"):
			_logic(getattr(self, role), role)
		for role in (*_DATA_VECTORS, *_OPTIONAL_VECTORS):
			handle = getattr(self, role)
			if handle is None and role in _OPTIONAL_VECTORS:
				continue
			if not isinstance(handle, LogicArrayObject):
				raise SignalBindingError(f"{role}: expected a logic vector")
		if len(self.wdata) not in (32, 64):
			raise SignalBindingError("wdata: AXI4-Lite requires 32 or 64 data bits")
		widths = {
			"rdata": len(self.wdata),
			"wstrb": len(self.wdata) // 8,
			"bresp": 2,
			"rresp": 2,
			"awprot": 3,
			"arprot": 3,
		}
		for role, width in widths.items():
			handle = getattr(self, role)
			if handle is not None and len(handle) != width:
				raise SignalBindingError(f"{role}: {handle._path} must be {width} bits wide")
		seen: set[str] = set()
		for role, handle in self._handles():
			if handle._path in seen:
				raise SignalBindingError(f"{role}: {handle._path} aliases another AXI4-Lite signal")
			seen.add(handle._path)

	def _handles(self) -> Iterator[tuple[str, _Control]]:
		for role in (*_CONTROLS, "awaddr", "araddr", *_DATA_VECTORS, *_OPTIONAL_VECTORS):
			if (handle := getattr(self, role)) is not None:
				yield role, handle

	@classmethod
	def bind(
		cls,
		entity: HierarchyObject | None = None,
		*,
		prefix: str = "",
		awaddr: Signal | None = None,
		awvalid: Signal | None = None,
		awready: Signal | None = None,
		wdata: Signal | None = None,
		wstrb: bool | Signal | None = None,
		wvalid: Signal | None = None,
		wready: Signal | None = None,
		bresp: bool | Signal | None = None,
		bvalid: Signal | None = None,
		bready: Signal | None = None,
		araddr: Signal | None = None,
		arvalid: Signal | None = None,
		arready: Signal | None = None,
		rdata: Signal | None = None,
		rresp: bool | Signal | None = None,
		rvalid: Signal | None = None,
		rready: Signal | None = None,
		awprot: bool | Signal = False,
		arprot: bool | Signal = False,
	) -> Self:
		"""Resolve each role by generated name, an explicit name, or a handle.

		Pass `False` to omit `wstrb`, `bresp`, or `rresp` independently.
		`None` or `True` resolves the generated name for those roles.
		"""
		stem = f"{prefix}_" if prefix else ""

		def signal(role: str, override: Signal | None) -> _Control:
			return _logic(_resolve(entity, stem + role if override is None else override, role), role)

		def vector(role: str, override: Signal | None) -> LogicArrayObject:
			handle = signal(role, override)
			if not isinstance(handle, LogicArrayObject):
				raise SignalBindingError(f"{role}: {handle._path} must be a logic vector")
			return handle

		def optional_vector(role: str, selection: bool | Signal | None) -> LogicArrayObject | None:
			return None if selection is False else vector(role, None if selection is True else selection)

		return cls(
			awaddr=signal("awaddr", awaddr),
			awvalid=signal("awvalid", awvalid),
			awready=signal("awready", awready),
			wdata=vector("wdata", wdata),
			wstrb=optional_vector("wstrb", wstrb),
			wvalid=signal("wvalid", wvalid),
			wready=signal("wready", wready),
			bresp=optional_vector("bresp", bresp),
			bvalid=signal("bvalid", bvalid),
			bready=signal("bready", bready),
			araddr=signal("araddr", araddr),
			arvalid=signal("arvalid", arvalid),
			arready=signal("arready", arready),
			rdata=vector("rdata", rdata),
			rresp=optional_vector("rresp", rresp),
			rvalid=signal("rvalid", rvalid),
			rready=signal("rready", rready),
			awprot=optional_vector("awprot", awprot),
			arprot=optional_vector("arprot", arprot),
			_entity=entity,
		)

	def resolve_clock(self, clock: Signal) -> _Control:
		"""Resolve a one-bit clock independent of the bus naming defaults."""
		handle = _control(_resolve(self._entity, clock, "clock"), "clock")
		if any(handle._path == other._path for _, other in self._handles()):
			raise SignalBindingError("clock must be separate from AXI4-Lite signals")
		return handle


class AxiLiteResponse(IntEnum):
	"""AXI4-Lite response codes; the exclusive-access encoding is invalid."""

	OKAY = 0
	SLVERR = 2
	DECERR = 3

	def is_ok(self) -> bool:
		"""Return whether this response is `OKAY`."""
		return self is AxiLiteResponse.OKAY


@dataclass(frozen=True)
class AxiLiteReadResult:
	"""A read's independent logic snapshot and response, including on device errors."""

	data: LogicArray
	response: AxiLiteResponse


def _checked_int(value: int, width: int, role: str) -> int:
	if type(value) is not int:
		raise TypeError(f"{role}: expected an integer")
	if not 0 <= value < 1 << width:
		raise ValueError(f"{role}: expected an unsigned {width}-bit value")
	return value


def _word_bits(value: int | LogicArray, width: int, role: str) -> str:
	if isinstance(value, LogicArray):
		if len(value) != width:
			raise ValueError(f"{role}: expected a {width}-bit LogicArray, got {len(value)} bits")
		return str(value)
	if type(value) is not int:
		raise TypeError(f"{role}: expected an integer or LogicArray")
	_checked_int(value, width, role)
	return f"{value:0{width}b}"


def _response_bits(bits: str | None, handle: LogicArrayObject | None, role: str) -> AxiLiteResponse:
	match bits:
		case None | "00":
			return AxiLiteResponse.OKAY
		case "10":
			return AxiLiteResponse.SLVERR
		case "11":
			return AxiLiteResponse.DECERR
		case _:
			assert handle is not None
			raise ProtocolValueError(f"{role} ({handle._path}): invalid AXI4-Lite response {bits}")


def _drive(handle: _Control, bits: str) -> None:
	# Write bits independent of the simulator's interpretation of signed handles.
	handle.set(Logic(bits) if len(bits) == 1 else LogicArray(bits))


@dataclass(slots=True)
class _Request:
	address: str
	prot: str
	data: str = ""
	strobe: str = ""
	done: Event = field(default_factory=Event)
	task: Task[None] | None = None
	offered: bool = False
	settled: bool = False
	detached: bool = False
	error: Exception | None = None
	result: AxiLiteResponse | AxiLiteReadResult | None = None


@dataclass(slots=True)
class _Pause:
	iterator: Iterator[bool | int]
	paused: bool = False


class AxiLiteMaster:
	"""Issue one aligned word read and write concurrently on an AXI4-Lite bus.

	Await `initialise()` before traffic. Drive on falling edges and sample at
	rising edges before HDL updates. Clocks must contain literal 0/1 values.
	Pass a separate reset handle or name to monitor reset without driving it.
	`reset_active_high=False` selects active-low reset.
	"""

	def __init__(
		self,
		bus: AxiLiteBus,
		clock: Signal,
		*,
		reset: Signal | None = None,
		reset_active_high: bool = False,
	) -> None:
		self._bus = bus
		self._clock = bus.resolve_clock(clock)
		if type(reset_active_high) is not bool:
			raise TypeError("reset_active_high must be a bool")
		self._reset = None if reset is None else _control(_resolve(bus._entity, reset, "reset"), "reset")
		if self._reset is not None and (
			self._reset.is_const or self._reset._path in {self._clock._path, *(h._path for _, h in bus._handles())}
		):
			raise SignalBindingError("reset must be mutable and separate from clock and AXI4-Lite signals")
		self._reset_active_high = reset_active_high
		for role in _OUTPUTS:
			handle = getattr(bus, role)
			if handle is not None and handle.is_const:
				raise SignalBindingError(f"{role}: {handle._path} must be writable")
		self._ready = False
		self._initialised = False
		self._changing = False
		self._changed = Event()
		self._monitor: Task[None] | None = None
		self._cycle: Task[None] | None = None
		self._monitor_id: object | None = None
		self._cycle_id: object | None = None
		self._pin: str | None = None
		self._cleared = False
		self._fault: Exception | None = None
		self._requests: dict[_Direction, _Request] = {}
		self._direction_faults: dict[_Direction, Exception] = {}
		self._unsafe: set[_Direction] = set()
		self._pauses: dict[_Channel, _Pause] = {}
		self._pause_task: Task[None] | None = None

	def _notify(self) -> None:
		self._changed.set()
		self._changed = Event()

	def _clear(self) -> None:
		for role in _OUTPUTS:
			if (handle := getattr(self._bus, role)) is not None:
				_drive(handle, "0" * _width(handle))

	def _stop_pause(self) -> None:
		task, self._pause_task = self._pause_task, None
		if task is not None and task is not current_task():
			task.cancel()
		for pattern in self._pauses.values():
			pattern.paused = False

	def _invalidate(self, error: Exception, *, peer_reset: bool = False) -> None:
		self._ready = False
		self._stop_pause()
		requests, self._requests = self._requests, {}
		for direction, request in requests.items():
			if request.offered and not request.settled:
				self._unsafe.add(direction)
			if request.task is not None and request.task is not current_task():
				request.task.cancel()
			if request.error is None:
				request.error = error
			request.done.set()
		if peer_reset:
			self._unsafe.clear()
		self._notify()

	def _stop_monitor(self) -> None:
		self._monitor_id = self._cycle_id = None
		for task in (self._monitor, self._cycle):
			if task is not None and task is not current_task():
				task.cancel()
		self._monitor = self._cycle = None
		self._pin = None

	def _observe_reset(self) -> None:
		pin = self._reset
		if pin is None or self._monitor_id is None:
			return
		value = str(pin.get())
		if value == self._pin:
			return
		self._pin = value
		self._cleared = False
		if value not in ("0", "1") and self._fault is None:
			self._fault = ProtocolValueError(f"reset ({pin._path}) must be 0 or 1, got {value}")
		asserted = value == ("1" if self._reset_active_high else "0")
		self._invalidate(self._fault or TransferReset("AXI4-Lite reset interrupted the request"), peer_reset=asserted)
		cycle_id = self._cycle_id = object()
		if self._cycle is not None and self._cycle is not current_task():
			self._cycle.cancel()
		self._cycle = cocotb.start_soon(self._settle_reset(cycle_id, value in ("0", "1") and not asserted))
		_log.debug("reset %s=%s", pin._path, value)

	def _fail(self, error: Exception) -> None:
		if self._fault is None:
			self._fault = error
		self._invalidate(self._fault)

	async def _watch_reset(self, monitor_id: object) -> None:
		assert self._reset is not None
		pin = self._reset
		try:
			if current_gpi_trigger() is not ReadOnly():
				await ReadOnly()
			while self._monitor_id is monitor_id:
				self._observe_reset()
				await ValueChange(pin)
		except Exception as exc:
			if self._monitor_id is monitor_id:
				self._fail(exc)

	async def _settle_reset(self, cycle_id: object, inactive: bool) -> None:
		try:
			if current_gpi_trigger() is ReadOnly():
				await Timer(1, unit="step")
			if self._cycle_id is not cycle_id:
				return
			self._clear()
			self._cleared = True
			self._notify()
			if inactive:
				for edge in (RisingEdge(self._clock), RisingEdge(self._clock), FallingEdge(self._clock)):
					await edge
					if self._cycle_id is not cycle_id:
						return
					self._observe_reset()
					if self._cycle_id is not cycle_id:
						return
				if self._fault is None:
					self._ready = True
					self._start_pause()
					self._notify()
		except Exception as exc:
			if self._cycle_id is cycle_id:
				self._fail(exc)

	async def initialise(self, *, peer_reset: bool = False) -> None:
		"""Clear local state and outputs without driving the DUT reset pin.

		Pass `peer_reset=True` only after arranging for the peer to discard
		partial requests and pending responses. Otherwise live or uncertain
		wire traffic prevents initialisation.
		"""
		if type(peer_reset) is not bool:
			raise TypeError("peer_reset must be a bool")
		if self._changing:
			raise EndpointStateError("initialise or close is in progress")
		if self._monitor_id is not None and self._pin is not None:
			self._observe_reset()
		if not peer_reset and (self._unsafe or any(req.offered for req in self._requests.values())):
			raise EndpointStateError("AXI4-Lite traffic must drain or the peer must reset before initialise()")
		self._changing = True
		self._initialised = False
		self._invalidate(TransferReset("AXI4-Lite initialisation interrupted the request"), peer_reset=peer_reset)
		self._stop_monitor()
		self._fault = None
		self._direction_faults.clear()
		self._cleared = False
		try:
			if self._reset is None:
				await FallingEdge(self._clock)
				self._clear()
				self._ready = True
			else:
				monitor_id = self._monitor_id = object()
				self._monitor = cocotb.start_soon(self._watch_reset(monitor_id))
				while not self._cleared and self._fault is None:
					await self._changed.wait()
			if self._fault is not None:
				raise self._fault
			self._initialised = True
			self._start_pause()
		finally:
			self._changing = False
			self._notify()

	async def wait_available(self) -> None:
		"""Wait for reset release after successful initialisation."""
		while True:
			self._check_setup()
			if self._ready:
				return
			await self._changed.wait()

	async def close(self) -> None:
		"""Stop the master and discard its pause patterns once traffic is safe."""
		if self._changing:
			raise EndpointStateError("initialise or close is in progress")
		if self._monitor_id is not None and self._pin is not None:
			self._observe_reset()
		if self._unsafe or any(req.offered for req in self._requests.values()):
			raise EndpointStateError("AXI4-Lite traffic must drain or the peer must reset before close()")
		self._changing = True
		self._initialised = False
		self._invalidate(TransferReset("AXI4-Lite close interrupted the request"))
		self._stop_monitor()
		self._pauses.clear()
		self._fault = None
		self._direction_faults.clear()
		try:
			if self._reset is None:
				await FallingEdge(self._clock)
			elif current_gpi_trigger() is ReadOnly():
				await Timer(1, unit="step")
			self._clear()
		finally:
			self._changing = False
			self._notify()

	def _check_setup(self) -> None:
		if self._monitor_id is not None and self._pin is not None:
			self._observe_reset()
		if self._fault is not None:
			raise self._fault
		if self._changing or not self._initialised:
			raise EndpointStateError("await initialise() before using this AXI4-Lite master")

	def set_pause_generator(self, channel: _Channel, pattern: Iterable[bool | int] | None = None) -> None:
		"""Replace the selected channel's pattern, or unpause it with `None`."""
		if channel not in _CHANNELS:
			raise ValueError(f"unknown AXI4-Lite channel: {channel!r}")
		if isinstance(pattern, Sequence):
			values = tuple(_pause_bit(value) for value in pattern)
			iterator = cycle(values) if values else None
		else:
			iterator = None if pattern is None else iter(pattern)
		if iterator is None:
			self._pauses.pop(channel, None)
		else:
			self._pauses[channel] = _Pause(iterator)
		if not self._pauses:
			self._stop_pause()
		self._start_pause()

	def _start_pause(self) -> None:
		if self._initialised and self._ready and self._pauses and self._pause_task is None:
			self._pause_task = cocotb.start_soon(self._sample_pauses())

	def _paused(self, channel: _Channel) -> bool:
		pattern = self._pauses.get(channel)
		return pattern is not None and pattern.paused

	async def _sample_pauses(self) -> None:
		task = current_task()
		edge = RisingEdge(self._clock)
		try:
			while self._pause_task is task and self._pauses:
				await edge
				await ReadOnly()
				if self._pause_task is not task:
					return
				if self._reset is not None:
					self._observe_reset()
				for channel, pattern in tuple(self._pauses.items()):
					if self._pause_task is not task or self._pauses.get(channel) is not pattern:
						continue
					try:
						value = _pause_bit(next(pattern.iterator))
					except StopIteration:
						if self._pauses.get(channel) is pattern:
							del self._pauses[channel]
					except Exception as exc:
						if self._pauses.get(channel) is pattern:
							del self._pauses[channel]
							self._direction_failure("read" if channel in ("ar", "r") else "write", exc)
					else:
						pattern.paused = value
		except Exception as exc:
			if self._pause_task is task:
				self._fail(exc)
		finally:
			if self._pause_task is task:
				self._pause_task = None

	def _direction_failure(self, direction: _Direction, error: Exception) -> None:
		error = self._direction_faults.setdefault(direction, error)
		if (request := self._requests.get(direction)) is not None:
			if request.error is None:
				request.error = error
			if not request.offered:
				self._requests.pop(direction)
				assert request.task is not None
				request.task.cancel()
			request.done.set()

	def _address(self, address: int | LogicArray, handle: _Control) -> str:
		bits = _word_bits(address, _width(handle), "address")
		if type(address) is int and address % (len(self._bus.wdata) // 8):
			raise ValueError("address must be aligned to the AXI4-Lite data word")
		return bits

	@staticmethod
	def _protection(prot: int, handle: LogicArrayObject | None) -> str:
		_checked_int(prot, 3, "prot")
		if handle is None and prot:
			raise ValueError("non-zero prot requires a bound protection signal")
		return f"{prot:03b}"

	async def write(
		self, address: int | LogicArray, data: int | LogicArray, *, strobe: int | None = None, prot: int = 0
	) -> AxiLiteResponse:
		"""Write one word and return `OKAY` if `bresp` is omitted.

		Logic arrays supply the bits for `awaddr` and `wdata` at signal width.
		Integers must fit unsigned, and integer addresses must be word-aligned.
		Without `wstrb`, the mask must enable every byte lane.
		"""
		width = len(self._bus.wdata)
		lanes = width // 8
		full_mask = (1 << lanes) - 1
		if strobe is None:
			strobe = full_mask
		_checked_int(strobe, lanes, "strobe")
		if self._bus.wstrb is None and strobe != full_mask:
			raise ValueError("strobe must enable every byte lane without a bound wstrb signal")
		data_bits = _word_bits(data, width, "data")
		request = _Request(
			self._address(address, self._bus.awaddr),
			self._protection(prot, self._bus.awprot),
			data_bits,
			f"{strobe:0{lanes}b}",
		)
		return cast(AxiLiteResponse, await self._submit("write", request))

	async def read(self, address: int | LogicArray, *, prot: int = 0) -> AxiLiteReadResult:
		"""Read one word, with response `OKAY` if `rresp` is omitted.

		A logic array supplies the bits for `araddr` at signal width.
		An integer address must fit unsigned and be word-aligned.
		"""
		request = _Request(self._address(address, self._bus.araddr), self._protection(prot, self._bus.arprot))
		return cast(AxiLiteReadResult, await self._submit("read", request))

	async def _submit(self, direction: _Direction, request: _Request) -> AxiLiteResponse | AxiLiteReadResult:
		self._check_setup()
		if not self._ready:
			raise EndpointStateError("AXI4-Lite master is in reset or waiting for release")
		if direction in self._requests or direction in self._unsafe:
			raise EndpointStateError(f"AXI4-Lite {direction} is busy or requires peer reset")
		if direction in self._direction_faults:
			raise self._direction_faults[direction]
		self._requests[direction] = request
		request.task = cocotb.start_soon(self._run(direction, request))
		try:
			await request.done.wait()
		except BaseException:
			if self._requests.get(direction) is request:
				if request.offered:
					self._direction_faults.setdefault(
						direction, EndpointStateError(f"cancelled {direction}; initialise() required")
					)
				request.detached = True
				if request.task.done() or not request.offered:
					self._requests.pop(direction)
					if not request.task.done():
						request.task.cancel()
			raise
		if self._requests.get(direction) is request:
			if request.task.done():
				self._requests.pop(direction)
			else:
				# A pause iterator fault may wake the caller before the bus drains.
				request.detached = True
		if request.error is not None:
			raise request.error
		assert request.result is not None
		return request.result

	def _owns(self, direction: _Direction, request: _Request) -> bool:
		if self._reset is not None:
			self._observe_reset()
		return self._requests.get(direction) is request

	async def _run(self, direction: _Direction, request: _Request) -> None:
		try:
			result = await (self._write_word(request) if direction == "write" else self._read_word(request))
			if self._requests.get(direction) is request:
				assert result is not None
				request.result = result
				_log.debug("AXI4-Lite %s %s completed", direction, request.address)
		except Exception as exc:
			if self._requests.get(direction) is request:
				if request.offered and not request.settled:
					self._unsafe.add(direction)
				error = self._direction_faults.setdefault(direction, exc)
				if request.error is None:
					request.error = error
		finally:
			if self._requests.get(direction) is request:
				if request.detached:
					self._requests.pop(direction)
				request.done.set()

	async def _write_word(self, request: _Request) -> AxiLiteResponse | None:
		bus = self._bus
		rise, fall = RisingEdge(self._clock), FallingEdge(self._clock)
		aw_offered = w_offered = aw_done = w_done = False
		aw_live = w_live = ready = False
		while True:
			await fall
			if not self._owns("write", request):
				return None
			if aw_live and aw_done:
				bus.awvalid.set(_LOW)
				aw_live = False
			if w_live and w_done:
				bus.wvalid.set(_LOW)
				w_live = False
			if not aw_offered and not self._paused("aw"):
				request.offered = aw_offered = aw_live = True
				_drive(bus.awaddr, request.address)
				if bus.awprot is not None:
					_drive(bus.awprot, request.prot)
				bus.awvalid.set(_HIGH)
			if not w_offered and not self._paused("w"):
				request.offered = w_offered = w_live = True
				_drive(bus.wdata, request.data)
				if bus.wstrb is not None:
					_drive(bus.wstrb, request.strobe)
				bus.wvalid.set(_HIGH)
			allow = aw_done and w_done and not self._paused("b")
			if ready != allow:
				bus.bready.set(_HIGH if allow else _LOW)
				ready = allow
			await rise
			if not self._owns("write", request):
				return None
			if aw_live:
				aw_done = _bit(bus.awready, "awready")
			if w_live:
				w_done = _bit(bus.wready, "wready")
			if ready and _bit(bus.bvalid, "bvalid"):
				response = None if bus.bresp is None else str(bus.bresp.get())
				await fall
				if not self._owns("write", request):
					return None
				bus.bready.set(_LOW)
				request.settled = True
				return _response_bits(response, bus.bresp, "bresp")

	async def _read_word(self, request: _Request) -> AxiLiteReadResult | None:
		bus = self._bus
		rise, fall = RisingEdge(self._clock), FallingEdge(self._clock)
		offered = accepted = live = ready = False
		while True:
			await fall
			if not self._owns("read", request):
				return None
			if live and accepted:
				bus.arvalid.set(_LOW)
				live = False
			if not offered and not self._paused("ar"):
				request.offered = offered = live = True
				_drive(bus.araddr, request.address)
				if bus.arprot is not None:
					_drive(bus.arprot, request.prot)
				bus.arvalid.set(_HIGH)
			allow = accepted and not self._paused("r")
			if ready != allow:
				bus.rready.set(_HIGH if allow else _LOW)
				ready = allow
			await rise
			if not self._owns("read", request):
				return None
			if live:
				accepted = _bit(bus.arready, "arready")
			if ready and _bit(bus.rvalid, "rvalid"):
				data = bus.rdata.get()
				response = None if bus.rresp is None else str(bus.rresp.get())
				await fall
				if not self._owns("read", request):
					return None
				bus.rready.set(_LOW)
				request.settled = True
				return AxiLiteReadResult(data, _response_bits(response, bus.rresp, "rresp"))


def _width(handle: _Control) -> int:
	return len(handle) if isinstance(handle, LogicArrayObject) else 1
