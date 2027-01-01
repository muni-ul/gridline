"""Build portable SystemVerilog and Python-derived self-checking vectors."""

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from .controller import Inputs, compile_controller, evaluate_controller, initial

RTL = """`timescale 1ns/1ps
// Gridline | Synchronous intersection controller
// Drive one positive clock edge per simulated second. Inputs are sampled together.
// Queue counts are unsigned. Lamps are encoded {red, yellow, green}.
// Inject: 00 normal, 01 illegal state, 10 conflicting greens, 11 occupancy timeout.
module gridline(
  input  logic clk, reset, adaptive, recover,
  input  logic [1:0] inject,
  input  logic [15:0] ns_count, ew_count,
  input  logic ns_sensor, ew_sensor, ns_emergency, ew_emergency, zone_clear,
  output logic [2:0] q, d, raw_ns, raw_ew, ns_lamps, ew_lamps,
  output logic [31:0] elapsed,
  output logic [3:0] blocked,
  output logic fault, moore_handoff, mealy_handoff
);
  @PARAMS@
  localparam logic [2:0] STOP = 3'b100, WARN_LAMP = 3'b010, GO = 3'b001;

  logic conflict_latched;
  wire [31:0] age = (&elapsed) ? elapsed : elapsed + 32'd1;
  wire [31:0] ns = !ns_sensor ? 0 : (ns_count == 0 ? 32'd1 : {16'd0, ns_count});
  wire [31:0] ew = !ew_sensor ? 0 : (ew_count == 0 ? 32'd1 : {16'd0, ew_count});
  wire [31:0] own_count = (q == S0) ? ns : ew;
  wire [31:0] other_count = (q == S0) ? ew : ns;
  wire competing = other_count != 0;
  wire urgent = ((q == S0) && ew_emergency) || ((q == S3) && ns_emergency);
  wire waiting = ((q == S2) || (q == S5)) && !zone_clear;
  wire invalid = (q == 3'b110 || q == 3'b111);

  // D predicts the next ordinary edge for the current sampled inputs.
  always_comb begin
    d = q;
    if (!fault) case (q)
      S0: begin
        if (age >= MIN_GREEN) begin
          if (urgent) d = S1;
          else if (!adaptive) begin
            if (age >= FIXED_GREEN) d = S1;
          end
          else if (!competing) d = q;
          else if (age >= MAX_GREEN) d = S1;
@RULES0@
        end
      end
      S1: if (age >= YELLOW) d = S2;
      S2: if (age >= ALL_RED && zone_clear) d = S3;
      S3: begin
        if (age >= MIN_GREEN) begin
          if (urgent) d = S4;
          else if (!adaptive) begin
            if (age >= FIXED_GREEN) d = S4;
          end
          else if (!competing) d = q;
          else if (age >= MAX_GREEN) d = S4;
@RULES3@
        end
      end
      S4: if (age >= YELLOW) d = S5;
      S5: if (age >= ALL_RED && zone_clear) d = S0;
      default: d = q;
    endcase
  end

  // Moore output decoder and independent safety interlock.
  always_comb begin
    case (q)
      S0: begin raw_ns = 3'b001; raw_ew = 3'b100; end
      S1: begin raw_ns = 3'b010; raw_ew = 3'b100; end
      S2: begin raw_ns = 3'b100; raw_ew = 3'b100; end
      S3: begin raw_ns = 3'b100; raw_ew = 3'b001; end
      S4: begin raw_ns = 3'b100; raw_ew = 3'b010; end
      S5: begin raw_ns = 3'b100; raw_ew = 3'b100; end
      default: begin raw_ns = STOP; raw_ew = STOP; end
    endcase
    if (conflict_latched) begin raw_ns = GO; raw_ew = GO; end
  end

  function automatic logic one_hot(input logic [2:0] lamp);
    one_hot = (lamp == STOP) || (lamp == WARN_LAMP) || (lamp == GO);
  endfunction
  wire unsafe_output = !one_hot(raw_ns) || !one_hot(raw_ew) ||
                       ((raw_ns != STOP) && (raw_ew != STOP));
  wire override_red = invalid || unsafe_output || fault;
  assign ns_lamps = override_red ? STOP : raw_ns;
  assign ew_lamps = override_red ? STOP : raw_ew;
  assign moore_handoff = !override_red && ((q == S1) || (q == S4));
  assign mealy_handoff = !override_red && (moore_handoff || urgent);

  // Reset and recovery enter clearance. A fault holds until explicitly cleared.
  always_ff @(posedge clk) begin
    if (reset || (recover && fault)) begin
      q <= @RESET@;
      elapsed <= 0;
      blocked <= 0;
      fault <= 0;
      conflict_latched <= 0;
    end else if (!fault) begin
      if (invalid || unsafe_output || inject != 0) begin
        fault <= 1;
        if (inject == 2'b01) q <= 3'b110;
        if (inject == 2'b10) conflict_latched <= 1;
      end else if (waiting && blocked >= 4'd7) begin
        fault <= 1;
      end else begin
        blocked <= waiting ? blocked + 4'd1 : 4'd0;
        elapsed <= (q == d) ? age : 0;
        q <= d;
      end
    end
  end
endmodule
"""

BENCH = """`timescale 1ns/1ps
// Expected samples come from the same controller definition in the Python engine.
module gridline_tb;
  logic clk, reset, adaptive, recover;
  logic [1:0] inject;
  logic [15:0] ns_count, ew_count;
  logic ns_sensor, ew_sensor, ns_emergency, ew_emergency, zone_clear;
  wire [2:0] q, d, raw_ns, raw_ew, ns_lamps, ew_lamps;
  wire [31:0] elapsed;
  wire [3:0] blocked;
  wire fault, moore_handoff, mealy_handoff;
  integer checks;
  gridline dut (.*);

  wire [56:0] actual = {q, d, raw_ns, raw_ew, ns_lamps, ew_lamps,
                        elapsed, blocked, fault, moore_handoff, mealy_handoff};

  task automatic check_edge(input logic [41:0] pins, input logic [56:0] expected);
    begin
      {reset, adaptive, recover, inject, ns_count, ew_count, ns_sensor, ew_sensor,
       ns_emergency, ew_emergency, zone_clear} = pins;
      #5 clk = 1;
      #1 checks = checks + 1;
      if (actual !== expected)
        $fatal(1, "Edge %0d expected %b, got %b", checks, expected, actual);
      if (ns_lamps != 3'b100 && ew_lamps != 3'b100)
        $fatal(1, "Conflicting outputs at edge %0d", checks);
      #4 clk = 0;
    end
  endtask

  initial begin
    clk = 0;
    checks = 0;
"""

NAMES = dict(
    current="own_count",
    opposing="other_count",
    elapsed="age",
    min="MIN_GREEN",
    max="MAX_GREEN",
    clear="zone_clear",
    demand="competing",
    emergency="urgent",
    true="1'b1",
    false="1'b0",
)


def expression(tree):
    if isinstance(tree, int):
        return f"32'd{tree}"
    if isinstance(tree, str):
        return NAMES[tree]
    op, *args = tree
    if not args:
        return NAMES[op]
    if op == "!":
        return f"(!{expression(args[0])})"
    return f"({expression(args[0])} {op} {expression(args[1])})"


def module(p):
    params = [f"localparam logic [2:0] S{i} = 3'b{bits};" for i, bits in enumerate(p.bits)]
    params.extend(
        [
            f"localparam logic [31:0] MIN_GREEN = {p.minimum}, MAX_GREEN = {p.maximum};",
            f"localparam logic [31:0] FIXED_GREEN = {p.fixed}, YELLOW = {p.yellow}, ALL_RED = {p.red};",
        ]
    )
    code = RTL.replace("@PARAMS@", "\n  ".join(params)).replace("@RESET@", f"S{p.reset}")
    for i in (0, 3):
        rules = [
            f"          else if ({expression(tree)}) d = S{target};"
            for tree, target in p.branches[i]
        ]
        code = code.replace(f"@RULES{i}@", "\n".join(rules))
    return code


def vectors(p):
    yield True, False, Inputs()
    for adaptive in (False, True):
        for t in range(4 * (p.maximum + p.fixed + p.yellow + p.red)):
            yield (
                False,
                adaptive,
                Inputs(
                    t % 9,
                    (t * 5) % 13,
                    t % 17 != 3,
                    t % 19 != 4,
                    t % 37 == 16,
                    t % 43 == 26,
                    t % 11 != 6,
                    t,
                ),
            )
    for issue in ("illegal", "conflict", "occupied"):
        for command in (issue, "", "recover"):
            yield False, True, Inputs(injection=command)
    for _ in range(9):
        yield False, True, Inputs(clear=False)
    yield False, True, Inputs(injection="recover")


def bench(p):
    c = initial(p)
    lines = [BENCH.rstrip()]
    lamps = {"R": "100", "Y": "010", "G": "001"}
    for reset, adaptive, i in vectors(p):
        mode = "adaptive" if adaptive else "fixed"
        c = initial(p, mode) if reset else evaluate_controller(p, c, i, mode)
        fault = {"illegal": 1, "conflict": 2, "occupied": 3}.get(i.injection, 0)
        signals = (i.ns_sensor, i.ew_sensor, i.ns_emergency, i.ew_emergency, i.clear)
        pins = (
            f"{reset:b}{adaptive:b}{i.injection == 'recover':b}_{fault:02b}_{i.ns:016b}_{i.ew:016b}_"
            + "".join(str(int(v)) for v in signals)
        )
        outputs = "_".join(lamps[v] for v in c.raw + c.lamps)
        word = f"{c.q}_{c.d}_{outputs}_{c.elapsed:032b}_{c.blocked:04b}_{c.fault:b}{c.moore:b}{c.mealy:b}"
        lines.append(f"    check_edge(42'b{pins}, 57'b{word});")
    lines.extend(
        ['    $display("Passed %0d edges", checks);', "    $finish;", "  end", "endmodule", ""]
    )
    return "\n".join(lines)


def archive(draft):
    program = compile_controller(draft)
    data = BytesIO()
    with ZipFile(data, "w", ZIP_DEFLATED) as out:
        out.writestr("gridline.sv", module(program))
        out.writestr("gridline_tb.sv", bench(program))
    return data.getvalue()
