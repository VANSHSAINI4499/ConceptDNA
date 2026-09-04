"""Replace the math-corrupted persisted explanations for the 60 pending
pdf_ingest questions with transcriptions from the source "Hints &
Solutions" pages (source_documents/<sol>/pages/page-00{02..10}.png),
read by eye.

SCOPE — writes only metadata: extra.answer_key.explanation and
extra.pdf_ingest.explanation_quality (-> "clean"). No status, verification,
options, stem, subject, standard, confidence touched. Pending questions
stay pending; a question whose STEM is also corrupted still needs its
own fix before it can be approved.

    python -m scripts.fix_corrupted_explanations_batch            # before/after
    python -m scripts.fix_corrupted_explanations_batch --apply
"""

import argparse
import copy
import sys

import app.questions.ingestion_models  # noqa: F401
import app.questions.source_document_models  # noqa: F401
from app.ai_pipeline.pdf_ingest.text_quality import assess
from app.core.db import SessionLocal
from app.questions.models import Question

# question_number -> explanation (plain text + inline $...$ LaTeX, KaTeX-safe)
NEW: dict[int, str] = {
    2: r"In trigonometric functions the arguments must be dimensionless. $Bx \Rightarrow [B] = L^{-1}$; $Dt \Rightarrow [D] = T^{-1}$. So $\dfrac{D}{B} = \dfrac{T^{-1}}{L^{-1}} = LT^{-1}$.",
    3: r"Distance formula: $\sqrt{(a+2)^2 + (3-6)^2} = 5 \Rightarrow (a+2)^2 + 9 = 25 \Rightarrow (a+2)^2 = 16 \Rightarrow a+2 = \pm 4 \Rightarrow a = 2 \text{ or } -6$.",
    6: r"$\sin 120^\circ = \sin 60^\circ = \dfrac{\sqrt{3}}{2}$; $\cos 15^\circ = \cos(45^\circ - 30^\circ) = \dfrac{\sqrt{2}(\sqrt{3}+1)}{4}$. $\Rightarrow$ ratio $= \dfrac{\sqrt{6}}{\sqrt{3}+1}$.",
    7: r"$P = \dfrac{a^3 b^2}{cd}$, so $\dfrac{\Delta P}{P}\times 100\% = \left(\dfrac{3\Delta a}{a} + \dfrac{2\Delta b}{b} + \dfrac{\Delta c}{c} + \dfrac{\Delta d}{d}\right)\times 100\% = 14\%$.",
    9: r"$0.1 = \left(1 - \dfrac{19}{20}\right)\text{MSD} \Rightarrow \dfrac{1}{10} = \dfrac{1}{20}\times 1\,\text{MSD} \Rightarrow 1\,\text{MSD} = 0.1\times 20 = 2\text{ mm}$.",
    10: r"Kinetic energy $KE = \tfrac{1}{2}mv^2$, with $m$ = mass $[M]$ and $v$ = velocity $[LT^{-1}]$. So $[KE] = [M]\times[LT^{-1}]^2 = [M]\times[L^2 T^{-2}] = [ML^2 T^{-2}]$ (Option A).",
    12: r"Comparing with $ax^2 + bx + c = 0$: $a = 2,\ b = 5,\ c = -12$. $x = \dfrac{-5 \pm \sqrt{5^2 - 4(2)(-12)}}{2\times 2} = \dfrac{-5 \pm \sqrt{121}}{4} = \dfrac{-5 \pm 11}{4} = \dfrac{3}{2},\ -4$.",
    13: r"Difference: $\Delta t = t_2 - t_1 = 50 - 20 = 30\ ^\circ\text{C}$. Error propagation (addition/subtraction): $\Delta(\Delta t) = \Delta t_1 + \Delta t_2 = 0.5 + 0.5 = 1\ ^\circ\text{C}$. Hence the temperature difference is $(30 \pm 1)\ ^\circ\text{C}$.",
    14: r"Using the distance formula for $(5, 7)$ and $(8, -5)$: $\sqrt{(8-5)^2 + (-5-7)^2} = \sqrt{3^2 + (-12)^2} = \sqrt{9 + 144} = \sqrt{153}$.",
    15: r"New force unit $F' = \dfrac{M'L'}{T'^2}$: $F' = \dfrac{\left(\tfrac{1}{10}\text{ kg}\right)(100\text{ m})}{(100\text{ s})^2} = 10^{-3}\text{ N}$. So $1\text{ N} = 10^3\,F'$.",
    16: r"Significant figures: $0.007 \to 1$; $2.64\times 10^{24} \to 3$; $0.0006032 \to 4$; $6.3200 \to 5$. The highest is 5 significant figures.",
    17: r"For $ax^2 + bx + c = 0$, sum of roots $= -\dfrac{b}{a}$. Here $2x^2 - 4x + 5 = 0$, so sum $= -\dfrac{-4}{2} = 2$.",
    19: r"$y = \dfrac{3}{2}x - 3$. For the $y$-intercept put $x = 0$; for the $x$-intercept put $y = 0$. This gives $x = 2$ and $y = -3$.",
    20: r"$V = (100 \pm 5)\text{ V}$, $I = (10 \pm 0.2)\text{ A}$, $R = \dfrac{V}{I}$. Maximum percentage error: $\dfrac{\Delta R}{R}\times 100 = \dfrac{\Delta V}{V}\times 100 + \dfrac{\Delta I}{I}\times 100 = \dfrac{5}{100}\times 100 + \dfrac{0.2}{10}\times 100 = 5 + 2 = 7\%$.",
    21: r"Pitch $= 5$ mm per rotation; circular divisions $= 100 \Rightarrow \text{L.C.} = \dfrac{5}{100} = 0.05\text{ mm}$.",
    22: r"Take $E \propto k\,p^a A^b T^c$ ($k$ dimensionless). $[E] = [ML^2 T^{-2}]$, $[p] = [MLT^{-1}]$, $[A] = [L^2]$, $[T] = [T]$. Then $ML^2 T^{-2} = M^a L^{2b+a} T^{-a+c}$. By homogeneity: $a = 1$; $2b + a = 2 \Rightarrow b = \tfrac{1}{2}$; $-a + c = -2 \Rightarrow c = -1$. Hence $E = pA^{1/2}T^{-1}$.",
    23: r"Line $y = x$; circle $x^2 + y^2 = (4\sqrt{2})^2$, centre $(0,0)$, radius $4\sqrt{2}$. At intersection points $(a, a)$ and $(-a, -a)$: $x^2 + x^2 = 32 \Rightarrow 2x^2 = 32 \Rightarrow x = \pm 4$. So the line meets the circle at $(4, 4)$ and $(-4, -4)$.",
    25: r"$V = \alpha t + \beta x + \gamma$ with $[V] = [LT^{-1}]$. Term $\alpha t$: $[\alpha][T] = [LT^{-1}] \Rightarrow [\alpha] = [LT^{-2}]$. Term $\beta x$: $[\beta][L] = [LT^{-1}] \Rightarrow [\beta] = [T^{-1}]$. Term $\gamma$: $[\gamma] = [LT^{-1}]$.",
    26: r"Viscous force $F = 6\pi\eta r v \Rightarrow \eta = \dfrac{F}{rv}$. $[\eta] = \dfrac{[MLT^{-2}]}{[L][LT^{-1}]} = [ML^{-1}T^{-1}]$.",
    27: r"$\sqrt{0.999} = (1 - 0.001)^{1/2} \approx 1 - \tfrac{1}{2}(0.001)$ (using $(1+x)^n \approx 1 + nx$) $= 0.9995$.",
    29: r"$V = a^3 \Rightarrow \dfrac{\Delta V}{V}\times 100 = 3\,\dfrac{\Delta a}{a}\times 100 = 3 \times 2\% = 6\%$.",
    30: r"Main scale has $n$ divisions per cm, so $1\ \text{MSD} = \dfrac{1}{n}\text{ cm}$. $n$ VSD $= (n-1)$ MSD $\Rightarrow 1\ \text{VSD} = \dfrac{n-1}{n}\times\dfrac{1}{n} = \dfrac{n-1}{n^2}\text{ cm}$. $\text{L.C.} = 1\ \text{MSD} - 1\ \text{VSD} = \dfrac{1}{n} - \dfrac{n-1}{n^2} = \dfrac{1}{n^2}\text{ cm}$.",
    31: r"$\displaystyle\int_{-1}^{1}(ax^2 + b)\,dx = a\int_{-1}^{1}x^2\,dx + b\int_{-1}^{1}dx = a\left[\dfrac{x^3}{3}\right]_{-1}^{1} + b\,[x]_{-1}^{1} = a\left(\dfrac{2}{3}\right) + 2b$.",
    33: r"$F = M^1 L^1 T^{-2} \Rightarrow T^2 = \dfrac{M^1 L^1}{F} \Rightarrow T = M^{1/2} L^{1/2} F^{-1/2}$.",
    35: r"$\displaystyle\int_{-1}^{1} e^x\,dx = [e^x]_{-1}^{1} = e^1 - e^{-1} = e - \dfrac{1}{e} = \dfrac{e^2 - 1}{e}$.",
    36: r"$\sqrt{1 + 2\sin\tfrac{\theta}{2}\cos\tfrac{\theta}{2}}$ (using $\sin 2\theta = 2\sin\theta\cos\theta$) $= \sqrt{\sin^2\tfrac{\theta}{2} + \cos^2\tfrac{\theta}{2} + 2\sin\tfrac{\theta}{2}\cos\tfrac{\theta}{2}} = \sqrt{\left(\sin\tfrac{\theta}{2} + \cos\tfrac{\theta}{2}\right)^2} = \sin\tfrac{\theta}{2} + \cos\tfrac{\theta}{2}$.",
    37: r"$(4 + 0.04)^3 = \left[4\left(1 + \tfrac{1}{100}\right)\right]^3 = 4^3\left(1 + \tfrac{3}{100}\right) = 64 \times \dfrac{103}{100} = 65.92$.",
    38: r"Distance $= $ speed $\times$ time $= 3\times 10^8 \times 480 = 1440\times 10^8\text{ m} = \dfrac{1440\times 10^8}{10^3}\text{ km} = 1.44\times 10^8\text{ km}$. Order of magnitude $= 8$.",
    39: r"$\displaystyle\int(\cos x + x)\,dx = \int\cos x\,dx + \int x\,dx = \sin x + \dfrac{x^2}{2} + c$.",
    40: r"$a_1 = 50,\ a_2 = 46 \Rightarrow d = 46 - 50 = -4$. $S = \dfrac{n}{2}\big(2a + (n-1)d\big) = \dfrac{10}{2}\big(2\times 50 + 9(-4)\big) = 5(100 - 36) = 5\times 64 = 320$.",
    41: r"Each term of $v = \sqrt{ab} + bt + \dfrac{c}{d+t}$ must be a velocity. $\sqrt{ab}$ is velocity $\Rightarrow ab$ has $[L^2 T^{-2}]$. $bt$ is velocity $\Rightarrow b$ is $[LT^{-2}]$ (acceleration), so $a$ is $[L]$ (distance). $\dfrac{c}{d+t}$ is velocity with $(d+t)$ as $[T]$, so $c$ is $[L]$ (distance) and $d$ is $[T]$. Order: distance, acceleration, distance, time.",
    42: r"$\sin(-\theta) = -\sin\theta$. $\sin(-150^\circ) = -\sin 150^\circ = -\sin(90^\circ + 60^\circ) = -\cos 60^\circ = -\dfrac{1}{2}$.",
    43: r"$y = \sin x + \cos x \Rightarrow \dfrac{dy}{dx} = \cos x - \sin x \Rightarrow \dfrac{d^2 y}{dx^2} = -\sin x - \cos x = -(\sin x + \cos x)$.",
    44: r"Here $a = 1,\ r = \dfrac{1}{2}$. So $S_\infty = \dfrac{a}{1 - r} = \dfrac{1}{1 - \tfrac{1}{2}} = 2$.",
    52: r"Threshold energy for emission $= h\nu_0 = 6.6\times 10^{-34} \times 4\times 10^{14} = 2.64\times 10^{-19}\text{ J}$.",
    53: r"$p = \dfrac{h}{\lambda} = \dfrac{6.626\times 10^{-34}}{10^{-20}\times 10^{-10}} = 6.626\times 10^{-4}$.",
    54: r"$E_n = -13.6\,\dfrac{Z^2}{n^2}\text{ eV}$. $E_1 = -13.6\times\dfrac{1}{1} = -13.6\text{ eV}$; $E_2 = -13.6\times\dfrac{1}{4} = -3.4\text{ eV}$; $E_3 = -13.6\times\dfrac{1}{9} = -1.51\text{ eV}$.",
    55: r"Total nodes $= n - 1 = 4 \Rightarrow n = 5$. Angular nodes $= \ell = 1 \Rightarrow$ p-orbital.",
    56: r"de Broglie: $\lambda = \dfrac{h}{p}$. $\lambda = \dfrac{6.6\times 10^{-34}}{3.3\times 10^{-24}} = 2\times 10^{-10}\text{ m} = 2\ \text{\AA}$.",
    60: r"$E = h\nu$.",
    61: r"$\bar\nu = \dfrac{1}{\lambda} = \dfrac{1}{4600\ \text{\AA}} = \dfrac{1}{4600\times 10^{-8}\text{ cm}} = 21739\text{ cm}^{-1}$.",
    62: r"$E = \dfrac{hc}{\lambda} = \dfrac{6.626\times 10^{-34}\times 3\times 10^8}{3.313\times 10^{-9}} = 6\times 10^{-17}\text{ J}$.",
    65: r"Energy of a photon $E = \dfrac{hc}{\lambda}$, so $E \propto \dfrac{1}{\lambda}$ — the graph of $E$ vs $\lambda$ is a rectangular hyperbola (decreasing).",
    66: r"$E_n = -R_H\,\dfrac{Z^2}{n^2}$. For He$^+$ (3rd orbit): $-R_H\left(\dfrac{2^2}{3^2}\right) = x \Rightarrow -R_H = \dfrac{9x}{4}$. For Be$^{3+}$ (4th orbit): $E = -R_H\,\dfrac{4^2}{4^2} = -R_H = \dfrac{9x}{4}$ J.",
    67: r"$\lambda = \dfrac{h}{mv}$.",
    68: r"$L = \sqrt{\ell(\ell+1)}\,\dfrac{h}{2\pi} = \sqrt{3(3+1)}\,\dfrac{h}{2\pi} = \sqrt{3}\,\dfrac{h}{\pi}$.",
    69: r"Number of electrons in a subshell $= 2(2\ell + 1) = 4\ell + 2$.",
    71: r"The electronic configuration of nitrogen $1s^2\,2s^2\,2p_x^1\,2p_y^1\,2p_z^1$ is according to Hund's rule, which requires each orbital of a subshell to be singly filled before pairing. Hence both statements are correct.",
    74: r"When electrons fall to the L-shell ($n = 2$) from higher levels, the lines are the Balmer series. $E_2 = \dfrac{-1312}{4} = -328\text{ kJ mol}^{-1}$.",
    76: r"For any orbit $\dfrac{KE}{E_\text{total}} = -1$. Given total energy $= -3.4$ eV, so $KE = -(-3.4\text{ eV}) = +3.4\text{ eV}$.",
    78: r"$E = \dfrac{hc}{\lambda} \Rightarrow E \propto \dfrac{1}{\lambda}$. The $n_4 \to n_1$ transition has the largest energy difference, hence the minimum wavelength.",
    79: r"$\bar\nu = 109677\text{ cm}^{-1}\left(\dfrac{1}{1^2} - \dfrac{1}{2^2}\right) = 109677\times\dfrac{3}{4} = 82258\text{ cm}^{-1}$. $\lambda = \dfrac{1}{\bar\nu} = \dfrac{1}{82258\text{ cm}^{-1}} = 1.216\times 10^{-5}\text{ cm} = 1216\ \text{\AA}$.",
    80: r"With $\Delta x = \Delta v$ and $\Delta x\cdot\Delta p \ge \dfrac{h}{4\pi}$: $\Delta x\,(m\,\Delta v) = \dfrac{h}{4\pi} \Rightarrow (\Delta v)^2 = \dfrac{h}{4\pi m} \Rightarrow \Delta v = \sqrt{\dfrac{h}{4\pi m}}$. Then $\Delta p = m\,\Delta v = \sqrt{\dfrac{mh}{4\pi}} = \dfrac{1}{2}\sqrt{\dfrac{mh}{\pi}}$.",
    81: r"$\lambda = \dfrac{h}{mv} = \dfrac{6.626\times 10^{-27}}{10^{-3}\times 10^{5}} = \dfrac{6.626\times 10^{-27}}{10^{2}} = 6.626\times 10^{-29}\text{ cm}$.",
    82: r"$\lambda = \dfrac{h}{mv} \Rightarrow v = \dfrac{h}{m\lambda}$. With $h = 6.626\times 10^{-34}$ Js, $m_e = 9.11\times 10^{-31}$ kg, $\lambda = 100\text{ nm} = 1\times 10^{-7}$ m: $v = \dfrac{6.626\times 10^{-34}}{(9.11\times 10^{-31})(1\times 10^{-7})} \approx 7.27\times 10^{3}\text{ m/s} = 7.27\times 10^{5}\text{ cm/s}$.",
    86: r"(A) $\Delta x\cdot\Delta p \ge \dfrac{h}{4\pi}$ — Heisenberg uncertainty principle. (B) $mvr = \dfrac{nh}{2\pi}$ — angular momentum is quantised. (C) $r_n = 0.529\,n^2\ \text{\AA}$ — Bohr radius of the H-atom. (D) $\lambda = \dfrac{h}{\sqrt{2m(KE)}}$ — de Broglie equation.",
    92: r"Robert Brown discovered the nucleus. Antonie van Leeuwenhoek first observed and described a living cell. Schleiden and Schwann formulated the cell theory.",
    119: r"Inside each cell is a dense membrane-bound structure called the nucleus. Cells differ greatly in size, shape and activities. The fluid matrix filling the cell is cytoplasm. Mycoplasmas, the smallest cells, are only about 0.3 $\mu$m in length. Cells vary greatly in size and can be disc-like, polygonal, columnar, cuboidal, thread-like or even irregular. Cell size may vary with function — e.g. xylem vessels are long because they form long water-carrying channels.",
    134: r"Columnar epithelial cells are long and narrow (tall and pillar-like), as shown in the figure.",
    135: r"All organisms are composed of cells. Some are composed of a single cell and are called unicellular organisms.",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        rows = {
            q.question_number: q
            for q in db.query(Question)
            .filter(Question.question_number.in_(list(NEW)), Question.extra["pdf_ingest"].isnot(None))
            .all()
        }
        missing = [n for n in NEW if n not in rows]
        if missing:
            print(f"WARN: not found: {missing}")

        stem_still_bad, now_fully_clean = [], []
        for n in sorted(NEW):
            q = rows.get(n)
            if q is None:
                continue
            opts = sorted(q.options, key=lambda o: o.order_index)
            tq = assess((q.stem_text or "") + " " + " ".join(o.content for o in opts))
            (now_fully_clean if tq.trusted else stem_still_bad).append(n)
            old = ((q.extra or {}).get("answer_key") or {}).get("explanation", "")
            print(f"Q{n:<4} status={q.status:<14} stem_ok={tq.trusted}")
            print(f"  old: {' '.join(old.split())[:90]!r}")
            print(f"  new: {NEW[n][:110]!r}")
            if args.apply:
                meta = copy.deepcopy(q.extra or {})
                meta.setdefault("answer_key", {})["explanation"] = NEW[n]
                meta.setdefault("pdf_ingest", {})["explanation_quality"] = "clean"
                q.extra = meta

        print(f"\nexplanations replaced: {len(rows)}")
        print(f"  now fully clean (stem also OK) -> approvable next: {len(now_fully_clean)}  {now_fully_clean}")
        print(f"  stem still corrupted (needs its own fix):          {len(stem_still_bad)}  {stem_still_bad}")

        if not args.apply:
            print("\nDRY RUN — re-run with --apply.")
            return 0
        db.commit()
        print("\nAPPLIED — explanation + explanation_quality only. Status/verification/stem/options untouched.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
