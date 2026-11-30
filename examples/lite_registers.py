# lite_registers.py
# SPDX-License-Identifier: CC0-1.0
# This file was created by an AI model: openai/gpt-6.2-sol

"""Write selected bytes and read register and error responses."""

import cocotb
from cocotb.clock import Clock
from cocotb.handle import HierarchyObject
from cocotb.triggers import RisingEdge

from coaxi import AxiLiteBus, AxiLiteMaster, AxiLiteResponse, to_unsigned


@cocotb.test(timeout_time=2000, timeout_unit="ns")
async def lite_registers(dut: HierarchyObject) -> None:
	bus = AxiLiteBus.bind(dut, prefix="s_axi", rresp="\\read-status!\\")
	master = AxiLiteMaster(bus, clock="aclk", reset="aresetn")
	cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start(start_high=False))
	await master.initialise()
	await RisingEdge(dut.aclk)
	dut.aresetn.value = 1
	await master.wait_available()

	assert (await master.write(0x10, 0x12345678)).is_ok()
	assert (await master.write(0x10, 0x0000AB00, strobe=0b0010)).is_ok()
	result = await master.read(0x10)
	assert result.response.is_ok()
	assert to_unsigned(result.data) == 0x1234AB78
	assert await master.write(0x18, 0) is AxiLiteResponse.SLVERR
	assert (await master.read(0x20)).response is AxiLiteResponse.DECERR

	await master.close()
