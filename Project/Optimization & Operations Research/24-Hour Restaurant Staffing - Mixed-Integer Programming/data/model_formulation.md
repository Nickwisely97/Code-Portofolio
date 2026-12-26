# Model formulation: monthly roster for a 24-hour restaurant

The roster is one mixed-integer linear program (MILP). Every rule below is a linear equation or inequality in the decision variables, and the objective is a linear cost in rupiah. The same constraint IDs are used in [constraints.csv](constraints.csv) and in `code/model.py`.

## 1. Shift codes

A shift code is **shift letter + break hour** (24-hour clock). Every shift lasts 9 hours, including one unpaid 1-hour break. The break must fall at the middle hour of the shift or one hour either side of it.

| Shift | Name | Time | Break options | Codes | Overtime options |
|---|---|---|---|---|---|
| A | Morning | 08:00-17:00 | 11:00, 12:00, 13:00 | A11, A12, A13 | up to 2 h after (17:00-19:00) |
| B | Afternoon | 16:00-01:00 | 19:00, 20:00, 21:00 | B19, B20, B21 | up to 2 h before (14:00-16:00) |
| C | Night | 00:00-09:00 | 03:00, 04:00, 05:00 | C03, C04, C05 | none |

How the times were chosen:
- Each shift overlaps the next by one hour (08-09, 16-17, 00-01), so there is a handover and never a gap.
- Overtime sits where demand climbs: after the morning shift into the dinner peak, and before the afternoon shift.

A shift belongs to the date it starts. The night shift starts at 00:00, so C on 4 January runs 00:00-09:00 on 4 January.

In the roster, `A12+2` means shift A with the break at 12:00 plus 2 overtime hours after it (08:00-19:00). `2+B20` means 2 overtime hours before shift B (14:00-01:00).

## 2. Sets and indices

| Symbol | Meaning |
|---|---|
| $F$, $P$, $E = F \cup P$ | full-time crew pool, daily-worker (harian lepas) pool, all crew |
| $D = \{1,\dots,31\}$ | days of January 2027 |
| $D_{\text{Sat}} \subset D$ | Saturdays whose Sunday is in the month |
| $T = \{0,\dots,24\lvert D\rvert-1\}$ | hours of the month, $t = 24(d-1) + \text{clock hour}$ |
| $S = \{A, B, C\}$ | shifts |
| $B_s$ | break hours allowed on shift $s$: $B_s = \{\text{start}_s+3,\ \text{start}_s+4,\ \text{start}_s+5\}$ |
| $K_s$ | overtime steps of shift $s$: $K_A = \{A1, A2\}$ (hours after), $K_B = \{B1, B2\}$ (hours before), $K_C = \emptyset$ |
| $\Gamma$ | pairs (shift on day $d$, shift on day $d+1$) whose rest falls below 8 hours |

## 3. Parameters

| Symbol | Meaning | Value |
|---|---|---|
| $r_t$ | crew needed in hour $t$: $\max\big(2,\ n_t + \mathbb{1}[n_t \ge 3]\big)$ with serving crew $n_t = \lceil \text{customers}_t \cdot 3 / 60 / 0.85 \rceil$ (one support crew only in busy hours) | from `demand_profile.csv` |
| $h_{s,b,d,t}$ | 1 if shift $s$ with its break at $b$, started on day $d$, puts the person on the floor in hour $t$ (the break hour is 0) | from `shifts.csv` |
| $g_{s,k,d,t}$ | 1 if overtime step $k$ of shift $s$ on day $d$ is hour $t$ | from `shifts.csv` |
| $c^F$ | monthly cost of a full-timer: UMP DKI 2026 × 1.30 loading | Rp7.45M |
| $c^P$ | cost of a daily-worker day: UMP / 21 × 1.10 | Rp300k |
| $\omega$ | hourly wage: UMP / 173 | Rp33,121 |
| $\alpha_1, \alpha_2$ | overtime multipliers, first hour and later hours of a day | 1.5, 2.0 |
| $c^N$ | meal and transport allowance per night shift | Rp35,000 |
| $\pi^-$, $\pi^+$ | cost of one crew-hour short, of one surplus crew-hour | Rp250,000, Rp1,000 |
| $\lambda_N, \lambda_W, \lambda_O$ | fairness weights: night spread, work-day spread, highest overtime | Rp20k, Rp20k, Rp10k |

All values, with their tested ranges and sources, are in [assumptions.csv](assumptions.csv).

## 4. Decision variables

| Variable | Type | Meaning |
|---|---|---|
| $x_{e,d,s,b}$ | binary | 1 if crew $e$ works shift $s$ on day $d$ **with the break at hour $b$**. Example: $x_{\text{FT01},\,4\text{ Jan},\,A,\,12} = 1$ is code A12 on 4 January. |
| $u_{e,d,s,k}$ | binary | 1 if full-timer $e$ works overtime step $k$ of shift $s$ on day $d$ |
| $z_e$ | binary | 1 if crew member $e$ is hired this month |
| $v_{e,d}$ | binary | 1 if full-timer $e$ works any overtime on day $d$ |
| $\sigma^-_t,\ \sigma^+_t$ | continuous $\ge 0$ | crew-hours short of, and above, the requirement in hour $t$ |
| $N^{\max}, N^{\min}, W^{\max}, W^{\min}, O^{\max}$ | continuous $\ge 0$ | fairness bounds over hired full-timers |

Shorthand, all linear in the variables:

$$y_{e,d,s} = \sum_{b \in B_s} x_{e,d,s,b} \quad\text{(works shift } s\text{)},\qquad w_{e,d} = \sum_{s \in S} y_{e,d,s} \quad\text{(works at all)},\qquad o_{e,d} = \sum_{s}\sum_{k \in K_s} u_{e,d,s,k} \quad\text{(overtime hours)}$$

## 5. Objective function

Minimise the monthly cost: labor, plus the penalty for crew-hours short (and a tiny one for surplus), plus the fairness penalties.

$$
\begin{aligned}
\min Z \;=\; & \underbrace{\sum_{e \in F} c^F z_e}_{\text{full-time pay}}
\;+\; \underbrace{\sum_{e \in P}\sum_{d} c^P w_{e,d}}_{\text{daily workers}}
\;+\; \underbrace{\sum_{e \in F}\sum_{d} \omega\big(\alpha_2\, o_{e,d} - (\alpha_2-\alpha_1)\, v_{e,d}\big)}_{\text{overtime: 1.5x first hour, 2x after}}
\;+\; \underbrace{\sum_{e}\sum_{d} c^N y_{e,d,C}}_{\text{night allowance}} \\
& +\; \underbrace{\sum_{t} \big(\pi^- \sigma^-_t + \pi^+ \sigma^+_t\big)}_{\text{S1 coverage}}
\;+\; \underbrace{\lambda_N (N^{\max}-N^{\min}) + \lambda_W (W^{\max}-W^{\min}) + \lambda_O\, O^{\max}}_{\text{S2-S4 fairness}}
\end{aligned}
$$

The overtime term is exact. On a day with $o$ overtime hours ($o \ge 1$, so $v = 1$), it costs $\omega(\alpha_2 o - 0.5) = \omega(1.5 + 2(o-1))$: the first hour is paid 1.5x and every later hour 2x, as PP 35/2021 requires.

## 6. Soft constraints (in the objective)

**S1 Coverage.** In every hour, the crew on the floor plus the shortfall minus the surplus equals the requirement:

$$\sum_{e}\sum_{d}\sum_{s}\sum_{b \in B_s} h_{s,b,d,t}\, x_{e,d,s,b} \;+\; \sum_{e \in F}\sum_{d}\sum_{s}\sum_{k \in K_s} g_{s,k,d,t}\, u_{e,d,s,k} \;+\; \sigma^-_t - \sigma^+_t \;=\; r_t \qquad \forall t \in T$$

**S2 Night fairness**, **S3 overtime fairness**, **S4 work-day fairness**, for every $e \in F$ (the $\lvert D\rvert(1-z_e)$ term switches the minimum off for crew who are not hired):

$$N^{\max} \ge \sum_d y_{e,d,C}, \qquad N^{\min} \le \sum_d y_{e,d,C} + \lvert D\rvert(1-z_e)$$
$$O^{\max} \ge \sum_d o_{e,d}$$
$$W^{\max} \ge \sum_d w_{e,d}, \qquad W^{\min} \le \sum_d w_{e,d} + \lvert D\rvert(1-z_e)$$

## 7. Hard constraints

**H0 Break window.** The break must fall at the middle hour of the 9-hour shift, or one hour either side. This is built into the variable itself: $x_{e,d,s,b}$ exists only for $b \in B_s$, so a break outside the window cannot be scheduled.

**H1 + H2 One shift a day, only if hired.**
$$w_{e,d} \le z_e \qquad \forall e, d$$

**H3 40-hour week** (UU 6/2023 Art. 77). At most 5 work days in any 7:
$$\sum_{i=0}^{6} w_{e,d+i} \le 5 \qquad \forall e,\ d = 1,\dots,\lvert D\rvert-6$$

**H4 Overtime only next to a worked shift.** The second hour is only allowed on top of the first:
$$u_{e,d,s,k_1} \le y_{e,d,s}, \qquad u_{e,d,s,k_2} \le u_{e,d,s,k_1} \qquad \forall e \in F, d, s$$

**H5 At most 2 overtime hours per shift** (company cap; the legal cap in PP 35/2021 Art. 26 is 4 h per day):
$$\sum_{k \in K_s} u_{e,d,s,k} \le 2$$
This holds automatically because $\lvert K_s\rvert \le 2$.

**H6 At most 18 overtime hours in any 7 days** (PP 35/2021 Art. 26):
$$\sum_{i=0}^{6} o_{e,d+i} \le 18 \qquad \forall e \in F, d$$

**H7 At least 8 hours rest between shifts**, overtime included. A shift $s_1$ on day $d$ and a shift $s_2$ on day $d+1$ conflict when
$$24 + \text{start}_{s_2} - (\text{start}_{s_1} + 9) - a - b < 8,$$
where $a$ is the overtime after $s_1$ and $b$ the overtime before $s_2$. For every conflicting pair in $\Gamma$, the two indicators cannot both be 1. With the shift times above, the conflicts are B then A (7 h rest), B then C (overlap) and A then C (7 h rest):
$$y_{e,d,B} + y_{e,d+1,A} \le 1, \qquad y_{e,d,B} + y_{e,d+1,C} \le 1, \qquad y_{e,d,A} + y_{e,d+1,C} \le 1$$
Overtime never creates an extra conflict here, because the remaining pairs have at least 15 h of rest.

**H8 Daily workers work fewer than 21 days** (PP 35/2021 Art. 10):
$$\sum_d w_{e,d} \le 20 \qquad \forall e \in P$$

**D1 Overtime-day indicator.** $v_{e,d} = 1$ exactly when there is overtime that day:
$$v_{e,d} \ge u_{e,d,s,k} \quad \forall s, k, \qquad v_{e,d} \le o_{e,d}$$

## 8. Company policies (hard, switched off one at a time in experiment 2)

**P1 Saturday or Sunday off every weekend** (full-timers):
$$w_{e,d} + w_{e,d+1} \le 1 \qquad \forall e \in F,\ d \in D_{\text{Sat}}$$

**P2 At most 2 days off in a row** (hired full-timers work at least once in any 3 days):
$$\sum_{i=0}^{2} w_{e,d+i} \ge z_e$$

**P3 No isolated work day** (no off-work-off):
$$w_{e,d} \le w_{e,d-1} + w_{e,d+1}$$

**P4 At most 3 night shifts in a row:**
$$\sum_{i=0}^{3} y_{e,d+i,C} \le 3$$

**P5 No overtime on two consecutive days:**
$$v_{e,d} + v_{e,d+1} \le 1$$

Daily workers follow H0-H3, H7, H8 and P4. They work no overtime, and the weekend and day-off policies (P1-P3, P5) do not apply to them. Working both weekend days is what makes them useful.

## 9. How the model is solved

The model above is the definition. Three steps solve it without changing it:

1. **Exact aggregation of breaks.** The break hour enters only the coverage constraint S1; no rule about the person depends on it. So the solver decides $y_{e,d,s}$ (who works which shift) and an integer $m_{d,s,b}$ (how many crew on shift $s$ break at hour $b$), linked by $\sum_b m_{d,s,b} = \sum_e y_{e,d,s}$. Any solution of the $x$-model gives such $(y, m)$, and any $(y, m)$ gives back $x$ by handing the $m_{d,s,b}$ break slots to that day's crew (`roster.py`, which rotates break times between people). The optimum is the same, with about 10 times fewer binary variables.
2. **Aggregate relaxation, for a proven lower bound.** The same model is written with counts instead of names:
   - $n_{d,s}$ crew on shift $s$ on day $d$
   - $H$ full-timers hired
   - every per-person rule summed over people, e.g. P1 becomes $\sum_s n_{d,s} + \sum_s n_{d+1,s} \le H$

   Every real roster satisfies these sums, so the optimum of this smaller model is a lower bound on the cost of any roster. It solves to proven optimality in about a second.
3. **Large neighbourhood search (LNS).**
   - Start from a valid roster.
   - Repeatedly free a few crew members for the whole month, or every crew member inside a 7-10 day window, and fix everyone else.
   - Let HiGHS solve the freed part of the same model exactly. Keep the result if it is cheaper.

   Every roster the search accepts satisfies every constraint above. The report states the gap to the lower bound from step 2.

Solved with HiGHS (open source) through PuLP.
