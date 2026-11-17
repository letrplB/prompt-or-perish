/* chem.js — exact aqueous acid–base equilibria for the lecture SDK.
 * Every pH shown in the deck comes from here: charge balance with K_W, no hand-drawn curves.
 *
 * A solution = { systems: [{ c, pKa: [..], z0 }], cations: mol/L of spectator cations (Na⁺),
 *                anions: mol/L of spectator anions (Cl⁻), pKw }
 *   system: an acid family H_nA … A; c = total concentration; pKa ascending; z0 = charge of the fully
 *   protonated form (acetic acid 0, NH₄⁺ +1, H₃PO₄ 0, glycine-H⁺ +1). Species i (i protons removed) has charge z0 − i.
 */
(function (root) {
  const LN10 = Math.LN10;

  // fractions α_i of each species at [H⁺] = h
  function fractions(pKa, h) {
    const Ka = pKa.map((p) => Math.pow(10, -p));
    const terms = [1];
    let prod = 1;
    for (let i = 0; i < Ka.length; i++) { prod *= Ka[i] / h; terms.push(prod); }
    // normalise in a numerically safe way
    const max = Math.max(...terms);
    const s = terms.reduce((a, t) => a + t / max, 0);
    return terms.map((t) => t / max / s);
  }

  function chargeBalance(sol, pH) {
    const h = Math.pow(10, -pH);
    const Kw = Math.pow(10, -(sol.pKw ?? 14));
    let pos = h + (sol.cations || 0);
    let neg = Kw / h + (sol.anions || 0);
    for (const s of sol.systems || []) {
      const a = fractions(s.pKa, h);
      a.forEach((ai, i) => {
        const z = s.z0 - i;
        if (z > 0) pos += z * ai * s.c; else if (z < 0) neg += -z * ai * s.c;
      });
    }
    return pos - neg; // decreases monotonically with pH
  }

  // bisection on pH ∈ [−2, 16]
  function pH(sol) {
    let lo = -2, hi = 16;
    for (let k = 0; k < 80; k++) {
      const mid = (lo + hi) / 2;
      if (chargeBalance(sol, mid) > 0) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2;
  }

  /* Titration model.
   * sample: { V0 (mL), systems: [{ c, pKa, z0 }] (concentrations in the sample), cations, anions }
   * titrant: { type: 'base' | 'acid', c } (strong: NaOH or HCl)
   * returns a solution at added volume V (mL), with dilution.
   */
  function titrationSolution(sample, titrant, V) {
    const Vt = sample.V0 + V;
    const f = sample.V0 / Vt;
    const sol = {
      pKw: sample.pKw ?? 14,
      systems: (sample.systems || []).map((s) => ({ ...s, c: s.c * f })),
      cations: (sample.cations || 0) * f,
      anions: (sample.anions || 0) * f,
    };
    const add = titrant.c * V / Vt;
    if (titrant.type === 'base') sol.cations += add; else sol.anions += add;
    return sol;
  }
  const titrationPH = (sample, titrant, V) => pH(titrationSolution(sample, titrant, V));

  // species fractions of the first system at volume V (for bars / beaker)
  function titrationSpecies(sample, titrant, V) {
    const sol = titrationSolution(sample, titrant, V);
    const p = pH(sol);
    const s = sol.systems[0];
    return { pH: p, alpha: s ? fractions(s.pKa, Math.pow(10, -p)) : [] };
  }

  // equivalence volume(s): n(protons to move) / c(titrant)
  function equivalenceVolumes(sample, titrant) {
    const out = [];
    const s = (sample.systems || [])[0];
    if (s) {
      const n = s.c * sample.V0;
      const k = s.pKa.length;
      for (let i = 1; i <= k; i++) out.push(n * i / titrant.c);
    } else {
      const n = (titrant.type === 'base' ? sample.anions : sample.cations) * sample.V0;
      out.push(n / titrant.c);
    }
    return out;
  }

  // the systems used in the lecture (10 mL, 0.1 mol/L unless changed)
  function systems(c = 0.1, V0 = 10) {
    return {
      'hcl-naoh':   { label: 'HCl + NaOH',        sample: { V0, anions: c },                                   titrant: { type: 'base', c } },
      'hac-naoh':   { label: 'CH₃COOH + NaOH',   sample: { V0, systems: [{ c, pKa: [4.75], z0: 0 }] },        titrant: { type: 'base', c }, pKaLabel: 'pK_S(CH₃COOH) = 4,75' },
      'nh3-hcl':    { label: 'NH₃ + HCl',          sample: { V0, systems: [{ c, pKa: [9.25], z0: 1 }], cations: 0 },                  titrant: { type: 'acid', c }, pKaLabel: 'pK_S(NH₄⁺) = 9,25', trap: 4.75 },
      'nh4cl-naoh': { label: 'NH₄Cl + NaOH',       sample: { V0, systems: [{ c, pKa: [9.25], z0: 1 }], anions: c },                   titrant: { type: 'base', c }, pKaLabel: 'pK_S(NH₄⁺) = 9,25' },
      'naoh-hcl':   { label: 'NaOH + HCl',         sample: { V0, cations: c },                                  titrant: { type: 'acid', c } },
      'gly-naoh':   { label: 'Glycin-HCl + NaOH',  sample: { V0, systems: [{ c, pKa: [2.34, 9.60], z0: 1 }], anions: c }, titrant: { type: 'base', c } },
      'ass-naoh':   { label: 'Acetylsalicylsäure + NaOH', sample: { V0, systems: [{ c, pKa: [3.5], z0: 0 }] }, titrant: { type: 'base', c } },
      'h3po4-naoh': { label: 'H₃PO₄ + NaOH',       sample: { V0, systems: [{ c, pKa: [2.15, 7.20, 12.32], z0: 0 }] }, titrant: { type: 'base', c }, pKaLabel: 'pK_S 2,1 · 7,2 · 12,3' },
    };
  }
  // NH₃ is the deprotonated form: z0 = +1 family, but the sample contains NH₃, not NH₄⁺.
  // Charge balance: [H⁺] + [NH₄⁺] = [OH⁻] + [Cl⁻]; the family's charges are handled by fractions,
  // so no extra ion is needed (the "missing" counter-ion of NH₄⁺ is exactly what makes it NH₃).
  // For NH₄Cl the Cl⁻ is added as a spectator anion.

  const api = { fractions, chargeBalance, pH, titrationSolution, titrationPH, titrationSpecies, equivalenceVolumes, systems };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Chem = api;
})(typeof window !== 'undefined' ? window : globalThis);
