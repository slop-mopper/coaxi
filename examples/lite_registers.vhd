-- lite_registers.vhd
-- SPDX-License-Identifier: CC0-1.0
-- This file was created by an AI model: openai/gpt-6.2-sol

library ieee;
use ieee.std_logic_1164.all;

entity lite_registers is
	generic (data_width : positive := 32);
end entity;

architecture test of lite_registers is
	signal aclk : std_logic := '0';
	signal aresetn : std_logic := '0';
	signal allow_aw, allow_w, allow_ar : std_logic := '1';
	signal s_axi_awaddr, s_axi_araddr : std_logic_vector(7 downto 0) := (others => '0');
	signal s_axi_awprot, s_axi_arprot : std_logic_vector(2 downto 0) := "000";
	signal s_axi_awvalid, s_axi_awready, s_axi_wvalid, s_axi_wready : std_logic := '0';
	signal s_axi_bvalid, s_axi_bready, s_axi_arvalid, s_axi_arready : std_logic := '0';
	signal s_axi_rvalid, s_axi_rready : std_logic := '0';
	signal s_axi_wdata : std_logic_vector(0 to data_width - 1) := (others => '0');
	signal s_axi_rdata : std_logic_vector(data_width - 1 downto 0) := (others => '0');
	signal s_axi_wstrb : std_logic_vector(9 downto 10 - data_width / 8) := (others => '0');
	signal s_axi_bresp, \read-status!\ : std_logic_vector(1 downto 0) := "00";
	signal forced_response : std_logic_vector(1 downto 0) := "00";
	signal word : std_logic_vector(data_width - 1 downto 0) := (others => '0');
	signal address : std_logic_vector(7 downto 0) := (others => '0');
	signal data : std_logic_vector(word'range) := (others => '0');
	signal mask : std_logic_vector(data_width / 8 - 1 downto 0) := (others => '0');
	signal have_aw, have_w : boolean := false;
	signal cycle, aw_cycle, w_cycle, ar_cycle, b_cycle, r_cycle : natural := 0;
	signal aw_count, w_count, ar_count, b_count, r_count : natural := 0;
begin
	s_axi_awready <= allow_aw when not have_aw and s_axi_bvalid = '0' else '0';
	s_axi_wready <= allow_w when not have_w and s_axi_bvalid = '0' else '0';
	s_axi_arready <= allow_ar and not s_axi_rvalid;

	process (aclk, aresetn)
	begin
		if aresetn = '0' then
			have_aw <= false;
			have_w <= false;
			s_axi_bvalid <= '0';
			s_axi_rvalid <= '0';
			word <= (others => '0');
			cycle <= 0;
			aw_count <= 0;
			w_count <= 0;
			ar_count <= 0;
			b_count <= 0;
			r_count <= 0;
			aw_cycle <= 0;
			w_cycle <= 0;
			ar_cycle <= 0;
			b_cycle <= 0;
			r_cycle <= 0;
		elsif rising_edge(aclk) then
			cycle <= cycle + 1;
			if s_axi_awready = '1' and s_axi_awvalid = '1' then
				have_aw <= true;
				address <= s_axi_awaddr;
				aw_count <= aw_count + 1;
				aw_cycle <= cycle;
			end if;
			if s_axi_wready = '1' and s_axi_wvalid = '1' then
				have_w <= true;
				data <= s_axi_wdata;
				mask <= s_axi_wstrb;
				w_count <= w_count + 1;
				w_cycle <= cycle;
			end if;
			if have_aw and have_w then
				have_aw <= false;
				have_w <= false;
				s_axi_bvalid <= '1';
				case address is
					when x"10" =>
						for lane in mask'range loop
							if mask(lane) = '1' then
								word(lane * 8 + 7 downto lane * 8) <= data(lane * 8 + 7 downto lane * 8);
							end if;
						end loop;
						s_axi_bresp <= forced_response;
					when x"18" => s_axi_bresp <= "10";
					when others => s_axi_bresp <= "11";
				end case;
			end if;
			if s_axi_bvalid = '1' and s_axi_bready = '1' then
				s_axi_bvalid <= '0';
				b_count <= b_count + 1;
				b_cycle <= cycle;
			end if;
			if s_axi_arready = '1' and s_axi_arvalid = '1' then
				s_axi_rvalid <= '1';
				ar_count <= ar_count + 1;
				ar_cycle <= cycle;
				s_axi_rdata <= (others => '0');
				case s_axi_araddr is
					when x"10" =>
						s_axi_rdata <= word;
						\read-status!\ <= forced_response;
					when x"18" =>
						s_axi_rdata <= (others => 'X');
						\read-status!\ <= "10";
					when others => \read-status!\ <= "11";
				end case;
			end if;
			if s_axi_rvalid = '1' and s_axi_rready = '1' then
				s_axi_rvalid <= '0';
				r_count <= r_count + 1;
				r_cycle <= cycle;
			end if;
		end if;
	end process;
end architecture;
