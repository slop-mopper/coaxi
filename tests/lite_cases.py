# lite_cases.py
# SPDX-License-Identifier: CC0-1.0
# This file was created by an AI model: openai/gpt-6.2-sol

"""Exercise the Lite master against an independently clocked register target."""

from asyncio import CancelledError
from collections.abc import Coroutine
from dataclasses import replace
from typing import Any

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.handle import HierarchyObject
from cocotb.task import Task
from cocotb.types import LogicArray, Range
from cocotb.triggers import FallingEdge, RisingEdge, Timer, current_gpi_trigger

from coaxi import (
	AxiLiteBus,
	AxiLiteMaster,
	AxiLiteResponse,
	EndpointStateError,
	ProtocolValueError,
	SignalBindingError,
	TransferReset,
	to_unsigned,
)


async def _capture[T](operation: Coroutine[Any, Any, T]) -> T | Exception:
	try:
		return await operation
	except Exception as exc:
		return exc


def _bus(dut: HierarchyObject, *, prot: bool = True) -> AxiLiteBus:
	return AxiLiteBus.bind(dut, prefix="s_axi", rresp="\\read-status!\\", awprot=prot, arprot=prot)


async def _tick(dut: HierarchyObject, count: int = 1) -> None:
	for _ in range(count):
		await RisingEdge(dut.aclk)
	await Timer(1, unit="ns")


async def _start(
	dut: HierarchyObject, *, monitor: bool = True, prot: bool = True, bus: AxiLiteBus | None = None
) -> tuple[AxiLiteBus, AxiLiteMaster, Task[None]]:
	dut.aresetn.value = 0
	dut.allow_aw.value = dut.allow_w.value = dut.allow_ar.value = 1
	dut.forced_response.value = "00"
	await Timer(1, unit="ns")
	if bus is None:
		bus = _bus(dut, prot=prot)
	master = AxiLiteMaster(bus, "aclk", reset="aresetn" if monitor else None)
	clock = cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start(start_high=False))
	await master.initialise()
	await RisingEdge(dut.aclk)
	dut.aresetn.value = 1
	await _tick(dut)
	await master.wait_available()
	return bus, master, clock


@cocotb.test(timeout_time=4000, timeout_unit="ns")
async def binding_and_values(dut: HierarchyObject) -> None:
	bus, master, _ = await _start(dut)
	assert bus.wstrb is not None and bus.bresp is not None and bus.rresp is not None
	assert bus.rresp is _bus(dut).rresp
	assert (
		AxiLiteBus.bind(
			awaddr=bus.awaddr,
			awvalid=bus.awvalid,
			awready=bus.awready,
			wdata=bus.wdata,
			wstrb=bus.wstrb,
			wvalid=bus.wvalid,
			wready=bus.wready,
			bresp=bus.bresp,
			bvalid=bus.bvalid,
			bready=bus.bready,
			araddr=bus.araddr,
			arvalid=bus.arvalid,
			arready=bus.arready,
			rdata=bus.rdata,
			rresp=bus.rresp,
			rvalid=bus.rvalid,
			rready=bus.rready,
			awprot=bus.awprot,
			arprot=bus.arprot,
		)
		== bus
	)
	with pytest.raises(SignalBindingError, match="aliases"):
		replace(bus, araddr=bus.awaddr)
	with pytest.raises(SignalBindingError, match="wstrb"):
		replace(bus, wstrb=bus.bresp)
	with pytest.raises(SignalBindingError, match="bresp"):
		replace(bus, bresp=bus.wstrb)
	with pytest.raises(SignalBindingError, match="rresp.*aliases"):
		replace(bus, rresp=bus.bresp)
	with pytest.raises(SignalBindingError, match="awprot"):
		replace(bus, awprot=bus.rresp)
	with pytest.raises(SignalBindingError, match="clock"):
		AxiLiteMaster(bus, bus.rready)
	with pytest.raises(SignalBindingError, match="reset"):
		AxiLiteMaster(bus, "aclk", reset=bus.bready)
	with pytest.raises(ValueError, match="aligned"):
		await master.read(0x11)
	for mask in (-1, 1 << len(bus.wstrb)):
		with pytest.raises(ValueError, match="strobe"):
			await master.write(0x10, 0, strobe=mask)
	with pytest.raises(TypeError, match="address"):
		await master.write(True, 0)
	with pytest.raises(ValueError, match="data"):
		await master.write(0x10, 1 << len(bus.wdata))
	with pytest.raises(ValueError, match="prot"):
		await master.read(0, prot=8)
	assert int(dut.aw_count.value) == int(dut.ar_count.value) == 0
	assert bus.awprot is not None and bus.arprot is not None
	high_byte = 0xAB << (len(bus.wdata) - 8)
	assert (await master.write(0x10, high_byte | 0xAA, strobe=1 << (len(bus.wstrb) - 1), prot=5)).is_ok()
	assert str(bus.awprot.get()) == "101"
	assert (await master.write(0x10, 0x34, strobe=1)).is_ok()
	assert (await master.write(0x10, 0, strobe=0)).is_ok()
	result = await master.read(0x10, prot=3)
	assert current_gpi_trigger() is FallingEdge(dut.aclk)
	assert str(bus.arprot.get()) == "011"
	assert result.response.is_ok() and to_unsigned(result.data) == high_byte | 0x34
	assert await master.write(0x24 if len(bus.wstrb) == 4 else 0x20, 0) is AxiLiteResponse.DECERR
	assert await master.write(0x18, 0) is AxiLiteResponse.SLVERR
	bad = await master.read(0x18)
	assert bad.response is AxiLiteResponse.SLVERR and not bad.response.is_ok()
	assert str(bad.data) == "X" * len(bus.rdata)
	assert to_unsigned(result.data) == high_byte | 0x34
	assert int(dut.b_count.value) == int(dut.w_count.value) == int(dut.aw_count.value) == 5
	await master.close()
	with pytest.raises(SignalBindingError, match="rresp"):
		AxiLiteBus.bind(dut, prefix="s_axi")


@cocotb.test(timeout_time=4000, timeout_unit="ns")
async def logic_array_arguments(dut: HierarchyObject) -> None:
	bus, master, _ = await _start(dut)
	write_width, read_width = len(dut.s_axi_awaddr), len(dut.s_axi_araddr)
	data_width = len(bus.wdata)
	for address in (-1, 1 << write_width, LogicArray("0" * (write_width - 1)), LogicArray("0" * (write_width + 1))):
		with pytest.raises(ValueError, match="address"):
			await master.write(address, 0)
	for address in (-1, 1 << read_width, LogicArray("0" * (read_width - 1)), LogicArray("0" * (read_width + 1))):
		with pytest.raises(ValueError, match="address"):
			await master.read(address)
	for data in (-1, 1 << data_width, LogicArray("0" * (data_width - 1)), LogicArray("0" * (data_width + 1))):
		with pytest.raises(ValueError, match="data"):
			await master.write(0x10, data)
	with pytest.raises(ValueError, match="aligned"):
		await master.write(0x11, 0)
	assert int(dut.aw_count.value) == int(dut.ar_count.value) == int(dut.w_count.value) == 0

	pattern = "UX01ZWLH-" + "0" * (data_width - 9)
	data = LogicArray(pattern, Range(11, "downto", 12 - data_width))
	address = LogicArray("00010000", Range(4, "to", 11))
	master.set_pause_generator("w", [True])
	await _tick(dut)
	writing = cocotb.start_soon(master.write(address, data))
	await _tick(dut, 3)
	assert int(dut.aw_count.value) == 1 and int(dut.w_count.value) == 0
	data[11] = "0"
	master.set_pause_generator("w")
	assert (await writing).is_ok()
	result = await master.read(address)
	assert result.response.is_ok()
	assert str(result.data) == pattern

	for bits in ("1UXZW-LH", "00010001"):
		raw = LogicArray(bits)
		assert await master.write(raw, 0) is AxiLiteResponse.DECERR
		assert str(dut.address.value) == bits
		assert (await master.read(raw)).response is AxiLiteResponse.DECERR
		assert str(bus.araddr.get()) == bits
	assert int(dut.aw_count.value) == int(dut.w_count.value) == int(dut.ar_count.value) == 3
	await master.close()


@cocotb.test(timeout_time=4000, timeout_unit="ns")
@cocotb.parametrize(wstrb=[False, True], bresp=[False, True], rresp=[False, True])
async def optional_signals(dut: HierarchyObject, wstrb: bool, bresp: bool, rresp: bool) -> None:
	bus = AxiLiteBus.bind(dut, prefix="s_axi", wstrb=wstrb, bresp=bresp, rresp="\\read-status!\\" if rresp else False)
	assert bus.wstrb is (dut.s_axi_wstrb if wstrb else None)
	assert bus.bresp is (dut.s_axi_bresp if bresp else None)
	assert bus.rresp is (dut["\\read-status!\\"] if rresp else None)
	dut.s_axi_wstrb.value = 1
	_, master, _ = await _start(dut, bus=bus)
	full_mask = (1 << (len(bus.wdata) // 8)) - 1
	if not wstrb:
		assert int(dut.s_axi_wstrb.value) == 1  # Initialisation did not clear the unbound pin.
		for mask in (0, 1):
			with pytest.raises(ValueError, match="strobe.*wstrb"):
				await master.write(0x10, 0, strobe=mask)
		dut.s_axi_wstrb.value = full_mask  # Model a target that always writes the whole word.
	for address in (0x11, 0x10 + len(bus.wdata) // 16):
		with pytest.raises(ValueError, match="aligned"):
			await master.write(address, 0)
		with pytest.raises(ValueError, match="aligned"):
			await master.read(address)
	assert int(dut.aw_count.value) == int(dut.w_count.value) == int(dut.ar_count.value) == 0

	dut.forced_response.value = "10"
	master.set_pause_generator("b", [True])
	master.set_pause_generator("r", [True])
	await _tick(dut)
	writing = cocotb.start_soon(master.write(0x10, 0x1234))
	await _tick(dut, 5)
	assert str(bus.bvalid.get()) == "1" and str(bus.bready.get()) == "0"
	assert int(dut.b_count.value) == 0 and not writing.done()
	master.set_pause_generator("b")
	expected_write = AxiLiteResponse.SLVERR if bresp else AxiLiteResponse.OKAY
	assert await writing is expected_write
	assert int(dut.b_count.value) == 1

	reading = cocotb.start_soon(master.read(0x10))
	await _tick(dut, 5)
	assert str(bus.rvalid.get()) == "1" and str(bus.rready.get()) == "0"
	assert int(dut.r_count.value) == 0 and not reading.done()
	master.set_pause_generator("r")
	result = await reading
	assert result.response is (AxiLiteResponse.SLVERR if rresp else AxiLiteResponse.OKAY)
	assert to_unsigned(result.data) == 0x1234 and int(dut.r_count.value) == 1
	assert await master.write(0x10, 0x5678, strobe=full_mask) is expected_write
	assert to_unsigned((await master.read(0x10)).data) == 0x5678
	await master.close()
	await Timer(1, unit="ns")
	assert int(dut.s_axi_wstrb.value) == (0 if wstrb else full_mask)


@cocotb.test(timeout_time=4000, timeout_unit="ns")
@cocotb.parametrize(first=["aw", "w", "both"])
async def independent_channels(dut: HierarchyObject, first: str) -> None:
	bus, master, _ = await _start(dut)
	master.set_pause_generator("b", [1])
	if first != "both":
		master.set_pause_generator("w" if first == "aw" else "aw", [True])
	await _tick(dut)
	writing = cocotb.start_soon(master.write(0x10, 0x42))
	await _tick(dut, 4)
	assert (int(dut.aw_count.value), int(dut.w_count.value)) == (int(first != "w"), int(first != "aw"))
	with pytest.raises(EndpointStateError, match="busy"):
		await master.write(0x10, 5)
	master.set_pause_generator("aw")
	master.set_pause_generator("w")
	await _tick(dut, 4)
	assert str(bus.bvalid.get()) == "1" and str(bus.bready.get()) == "0"
	assert not writing.done()
	if first == "aw":
		assert int(dut.aw_cycle.value) < int(dut.w_cycle.value)
	elif first == "w":
		assert int(dut.w_cycle.value) < int(dut.aw_cycle.value)
	else:
		assert int(dut.w_cycle.value) == int(dut.aw_cycle.value)
	master.set_pause_generator("ar", [True])
	master.set_pause_generator("r", [True])
	await _tick(dut)
	reading = cocotb.start_soon(master.read(0x10))
	await _tick(dut, 3)
	assert int(dut.ar_count.value) == 0 and str(bus.arvalid.get()) == "0"
	master.set_pause_generator("ar")
	await _tick(dut, 3)
	assert str(bus.rvalid.get()) == "1" and str(bus.rready.get()) == "0"
	assert int(dut.r_count.value) == 0 and not reading.done()
	with pytest.raises(EndpointStateError, match="busy"):
		await master.read(0x10)
	master.set_pause_generator("r", iter([True]))
	assert to_unsigned((await reading).data) == 0x42
	assert not writing.done()
	master.set_pause_generator("b")
	assert (await writing).is_ok()
	assert int(dut.aw_count.value) == int(dut.w_count.value) == int(dut.b_count.value) == 1
	assert int(dut.ar_count.value) == int(dut.r_count.value) == 1
	await master.close()


@cocotb.test(timeout_time=4000, timeout_unit="ns")
async def stable_offers(dut: HierarchyObject) -> None:
	bus, master, _ = await _start(dut)
	dut.allow_aw.value = dut.allow_w.value = dut.allow_ar.value = 0
	writing = cocotb.start_soon(master.write(0x10, 0xAB, strobe=5, prot=6))
	reading = cocotb.start_soon(master.read(0x20, prot=4))
	await _tick(dut, 3)
	assert bus.awprot is not None and bus.arprot is not None and bus.wstrb is not None
	handles = (
		bus.awaddr,
		bus.awprot,
		bus.awvalid,
		bus.wdata,
		bus.wstrb,
		bus.wvalid,
		bus.araddr,
		bus.arprot,
		bus.arvalid,
	)
	expected = (
		"00010000",
		"110",
		"1",
		f"{0xAB:0{len(bus.wdata)}b}",
		f"{5:0{len(bus.wstrb)}b}",
		"1",
		"00100000",
		"100",
		"1",
	)
	assert tuple(str(h.get()) for h in handles) == expected
	for channel in ("aw", "w", "ar"):
		master.set_pause_generator(channel, [1])
	await _tick(dut, 4)
	assert tuple(str(h.get()) for h in handles) == expected
	assert int(dut.aw_count.value) == int(dut.w_count.value) == int(dut.ar_count.value) == 0
	dut.allow_aw.value = dut.allow_w.value = dut.allow_ar.value = 1
	assert (await writing).is_ok()
	assert (await reading).response is AxiLiteResponse.DECERR
	await master.close()


@cocotb.test(timeout_time=5000, timeout_unit="ns")
async def cancellation_and_drain(dut: HierarchyObject) -> None:
	bus, master, _ = await _start(dut)
	for channel in ("aw", "w"):
		master.set_pause_generator(channel, [True])
	await _tick(dut)
	cancelled = cocotb.start_soon(master.write(0x10, 99))
	await _tick(dut, 3)
	cancelled.cancel()
	with pytest.raises(CancelledError):
		await cancelled
	assert int(dut.aw_count.value) == int(dut.w_count.value) == 0
	master.set_pause_generator("aw")
	cancelled = cocotb.start_soon(master.write(0x10, 0xCA))
	await _tick(dut, 4)
	assert int(dut.aw_count.value) == 1 and int(dut.w_count.value) == 0
	cancelled.cancel()
	with pytest.raises(CancelledError):
		await cancelled
	with pytest.raises(EndpointStateError, match="drain"):
		await master.initialise()
	with pytest.raises(EndpointStateError, match="drain"):
		await master.close()
	assert (await master.read(0x10)).response.is_ok()
	master.set_pause_generator("w")
	await _tick(dut, 8)
	assert int(dut.b_count.value) == int(dut.w_count.value) == 1 and str(bus.bready.get()) == "0"
	with pytest.raises(EndpointStateError, match="initialise"):
		await master.write(0x10, 0)
	assert to_unsigned((await master.read(0x10)).data) == 0xCA
	await master.initialise()
	await master.wait_available()
	assert (await master.write(0x10, 0x51)).is_ok()
	await master.close()


@cocotb.test(timeout_time=5000, timeout_unit="ns")
@cocotb.parametrize(pin=["0", "X"])
async def stopped_clock_reset(dut: HierarchyObject, pin: str) -> None:
	bus, master, clock = await _start(dut)
	dut.allow_aw.value = dut.allow_ar.value = 0
	master.set_pause_generator("w", [True])
	await _tick(dut)
	writing = cocotb.start_soon(_capture(master.write(0x10, 0x22)))
	reading = cocotb.start_soon(_capture(master.read(0x10)))
	await _tick(dut, 4)
	assert str(bus.awvalid.get()) == str(bus.arvalid.get()) == "1"
	clock.cancel()
	dut.aresetn.value = pin
	await Timer(1, unit="ns")
	error = TransferReset if pin == "0" else ProtocolValueError
	assert writing.done() and reading.done()
	assert isinstance(await writing, error) and isinstance(await reading, error)
	assert str(bus.awvalid.get()) == str(bus.arvalid.get()) == "0"
	if pin == "X":
		with pytest.raises(EndpointStateError, match="peer"):
			await master.initialise()
		dut.aresetn.value = 0
		await Timer(1, unit="ns")
		with pytest.raises(ProtocolValueError):
			await master.wait_available()
		await master.initialise()
	dut.allow_aw.value = dut.allow_ar.value = 1
	master.set_pause_generator("w")
	cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start(start_high=False))
	await RisingEdge(dut.aclk)
	dut.aresetn.value = 1
	await master.wait_available()
	assert (await master.write(0x10, 0x31)).is_ok()
	await master.close()


@cocotb.test(timeout_time=4000, timeout_unit="ns")
async def invalid_responses_and_local_recovery(dut: HierarchyObject) -> None:
	_, master, _ = await _start(dut, monitor=False, prot=False)
	with pytest.raises(ValueError, match="bound"):
		await master.read(0, prot=1)
	dut.forced_response.value = "01"
	with pytest.raises(ProtocolValueError, match="bresp"):
		await master.write(0x10, 0x34)
	dut.forced_response.value = "X0"
	with pytest.raises(ProtocolValueError, match="rresp"):
		await master.read(0x10)
	await master.initialise()
	dut.forced_response.value = "00"
	assert (await master.read(0x10)).response.is_ok()
	await master.close()
