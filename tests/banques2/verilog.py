#!/usr/bin/env python3
"""verilog.py : le passage d'une banque de code à l'autre (rapport 16) sur le vrai Verilog de la carte CPU : une copie de tb_cpu_rapide.v
d'IM-1-irchystem, dont le scénario « bank » est remplacé. 8 alignements dans la ligne de cache, 3 tours. Un témoin faux doit échouer."""
import glob
import os
import shutil
import subprocess
import sys
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.expanduser('~/Documents/IM-1-irchystem/')
D = R + '/build/banques2/verilog/'
os.makedirs(D, exist_ok=True)
for f in ['tb_cpu_rapide_gen.vh', 'im1_ref.v', 'sdram/sdram_model.v'] + [os.path.basename(x) for x in glob.glob(SRC + '*.hex')]:
    shutil.copy(SRC + f, D)
FRAG = r"""    integer jj;
    task img_pass; input [15:0] a; input integer k; input integer b;
        begin
            set_io(16'hF061, b ? 16'h0009 : 16'h0007);
            img_begin(a); nops(k); em_li(3'd4, 16'hF061); lw(3'd5, 3'd4, 6'd0); addi(3'd5, 3'd5, 6'd2); sw(3'd5, 3'd4, 6'd0);
            addi(3'd1, 3'd1, 6'd1);
            addi(3'd1, 3'd1, b ? 6'd8 : 6'd31);
            nops(k); addi(3'd5, 3'd5, 6'h3E); sw(3'd5, 3'd4, 6'd0);
            addi(3'd1, 3'd1, 6'd1);
            addi(3'd1, 3'd1, b ? 6'd30 : 6'd16);
            ret_; img_end;
        end
    endtask
    task build_bank;
        begin
            pp = 0; em_li(3'd6, DB);
            wait_sdram;
            for (jj = 0; jj < 8; jj = jj + 1) begin img_pass(16'hC000 + 64 * jj, jj, 0); img_pass(16'hC000 + 64 * jj, jj, 1); end
            set_io(16'hF061, 16'h0007);
            for (jj = 0; jj < 24; jj = jj + 1) begin
                em_li(3'd1, 0); call_win(16'hC000 + 64 * (jj % 8)); sw(3'd1, 3'd6, jj);
                want(jj, 26, 16'hFFFF);
            end
            em(16'h9000);
        end
    endtask

"""
s = open(SRC + 'tb_cpu_rapide.v').read()
i = s.index('    task build_bank;')
j = s.index('    task st_word', i)
s = s[:i] + FRAG + s[j:]
a = s.index('            build_bank;\n            load_and_run;')
s = s[:a] + '            build_bank; load_and_run; read_results;\n' + s[s.index('            fin;', a):]


def joue(nom, t):
    open(D + nom + '.v', 'w').write(t)
    subprocess.run(['iverilog', '-g2005', '-DIM1_SIM', '-s', 'tb_cpu_rapide_sdram_bank', '-o', nom, nom + '.v', 'im1_ref.v', 'sdram_model.v'],
                   cwd=D, check=True, stderr=subprocess.DEVNULL)
    o = subprocess.run(['vvp', '-n', nom], cwd=D, capture_output=True, text=True).stdout
    return [x for x in o.splitlines() if x.startswith(('OK', 'ECHEC'))][-1]


VRAI, FAUX = "b ? 6'd8 : 6'd31", "b ? 6'd9 : 6'd31"
assert s.count(VRAI) == 1
r1, r2 = joue('passage', s), joue('temoin', s.replace(VRAI, FAUX))
print(r1, '| témoin :', r2)
sys.exit(not (r1.startswith('OK') and r2.startswith('ECHEC')))
