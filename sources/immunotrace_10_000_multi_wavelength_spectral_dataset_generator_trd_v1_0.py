#!/usr/bin/env python3
"""
IMMUNOTRACE — TRD v1.0 Physics-Reconciled Synthetic Spectral Dataset Generator
==============================================================================
Generates 10,000+ (default: 12,000 spectra = 6,000 Pre/Post-Meal pairs) of
realistic, noise-augmented multi-modal dermal interstitial fluid (ISF) spectra
aligned to Master System Architecture TRD v1.0 (IT-SYS-TRD-001).

Transduction Channels Simulated per Sample:
  1. Zone 1 Electrochemistry (AD5941BCPZ + ADG708BRUZ):
     - 4 Chronoamperometric / Thiol-Redox channels: Glucose, Lactate, BHB,
       Extracellular GSH (with RBC hemolysis contamination physics).
  2. Stage 1 Reagentless Multi-Wavelength Optical Flow Cell (1.0 cm Z-Cell):
     - 25 UV-Vis-NIR absorption wavelengths (260 nm – 970 nm).
     - 3 Orthogonal 90-deg Auto-Fluorescence channels (348, 460, 480-500 nm).
     - Exact 2-column OMLC Prahl Oxy-/Deoxy-Hemoglobin (HbO2/HHb) tetramer
       extinction matrix (MW 64,500 Da) with variable dermal SpO2.
     - OMLC pure-water 970 nm cuvette-fill physics (0.191 AU @ 37.0 C) +
       thermal drift + air-bubble failure injection.
     - Dermal HSA clamp (280 nm, Trp-214 auto-fluorescence), Lakowicz IFE,
       Bilirubin (460 nm), Beta-Carotene (453 nm), Riboflavin (445 nm),
       Curcuminoids (425-435 nm + static HSA Trp-214 FRET quenching), and
       postprandial chylomicron Mie scattering.
  3. Stage 2 18-Spot 785 nm Gold Nanostar (AuNS) SERS Microarray (18 x 256 bins):
     - 15 Active Clinical/Wellness Analytes + 3 Physical Controls:
       Spot 16 (Bare AuNS background), Spot 17 (Non-Specific IgG fouling),
       Spot 18 (Na+ NaA43 DNAzyme volume clamp, Kd = 14 mM).
     - Mode A Signal-OFF Hairpin / Kinetic SERS: exact 40 s non-equilibrium
       isotherm theta(t_inc) + AuNS tip-curvature decay EF(d) ~ (a/(a+d))^12
       + S49 SOMAmer dual-site hs-CRP binding (Kd1 = 5 nM, Kd2 = 80 nM).
     - Mode B Signal-ON 4PL Sandwich SERS for femtomolar/low-picomolar targets
       (IL-6, TNF-a, IL-17A, Insulin, Female Free-T, MMP-3, ALT1, Extracell. NAD).
     - Relocated v(C-S)G internal standard at 630 cm^-1 on DTNB spots (avoiding
       716 cm^-1 DTNB collision), NIST SRM 2241 spectrometer throughput profile,
       4-MBA pH microenvironment jitter, Poisson/CMOS noise, and cosmic rays.

Outputs:
  - Multi-sheet Excel Workbook (.xlsx) containing all 12,000 Pre/Post-Meal
    records across 6 organized sheets (Audit Summary, 22-Analyte Registry,
    Metadata & 22 ISF Analytes, Zone 1 EC & Stage 1 25-Wavelength Optics,
    Stage 2 18-Spot SERS Peak/Ratio Features, and Sample Raw 256-Bin SERS).
  - Chunked compressed NPZ shards (or optional HDF5) for PyTorch PINN training.
  - Full CSV Metadata Manifest & JSON Biophysical Audit Dataset Card.

Dependencies:
  Required : numpy
  Excel    : openpyxl  (pip install openpyxl)
  Optional : h5py (for --format h5), torch (for PyTorch Dataset loader)

Usage Example:
  python immunotrace_synthetic_dataset_generator.py --num-pairs 6000 --format xlsx
  python immunotrace_synthetic_dataset_generator.py --num-pairs 6000 --format all --out-dir ./immunotrace_dataset_v1
"""

import argparse
import csv
import json
import math
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

# Optional dependencies handled gracefully
try:
    import openpyxl  # type: ignore
    from openpyxl.cell import WriteOnlyCell  # type: ignore
    from openpyxl.styles import Font, PatternFill  # type: ignore
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

try:
    import h5py  # type: ignore
    HAS_H5PY = True
except ImportError:
    HAS_H5PY = False

try:
    import torch
    from torch.utils.data import Dataset as TorchDataset
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False


# ============================================================================
# 1. FROZEN TRD v1.0 SPECTRAL GRIDS & 22-ANALYTE REGISTRY
# ============================================================================

# Stage 1 25-Wavelength UV-Vis-NIR Grid (nm)
STAGE1_WAVELENGTHS_NM = np.array([
    260.0, 280.0, 293.0, 340.0, 365.0,
    410.0, 415.0, 435.0, 460.0, 485.0, 510.0, 535.0,
    560.0, 585.0, 610.0, 645.0, 680.0, 705.0,
    730.0, 760.0, 810.0, 860.0, 900.0, 940.0, 970.0,
], dtype=np.float32)

# Stage 2 785 nm Stokes Raman Wavenumber Grid (400 to 1800 cm^-1, 256 bins)
SERS_WAVENUMBERS = np.linspace(400.0, 1800.0, 256, dtype=np.float32)

# Exact OMLC Prahl Oxyhemoglobin (HbO2) & Deoxyhemoglobin (HHb) Tetramer Extinction
# (M^-1 cm^-1, MW = 64,500 Da) across STAGE1_WAVELENGTHS_NM (TRD Table 2)
EPS_HBO2_25CH = np.array([
    116376.0, 131936.0, 93536.0, 107884.0, 89160.0,
    466840.0, 523080.0, 149076.0, 44480.0, 24925.0, 20035.2, 48338.0,
    32613.2, 30620.0, 1506.0, 397.8, 277.6, 300.4,
    390.0, 586.0, 864.0, 1092.0, 1198.0, 1214.0, 1162.0,
], dtype=np.float32)

EPS_HHB_25CH = np.array([
    116296.0, 118872.0, 88728.0, 108472.0, 137436.0,
    303956.0, 353222.0, 549600.0, 23388.8, 15378.0, 25773.6, 42840.0,
    53788.0, 33592.2, 9443.6, 4026.7, 2407.9, 1661.1,
    1102.2, 1548.5, 717.1, 694.3, 761.8, 693.4, 429.3,
], dtype=np.float32)


@dataclass(frozen=True)
class BiomarkerSpecV1:
    index: int
    name: str
    pillar: str
    channel_group: str
    unit: str
    mw_kda: float
    isf_plasma_ratio: float
    healthy_plasma_low: float
    healthy_plasma_high: float
    path_plasma_max: float
    molar_conv_from_unit: float
    sers_spot_idx: Optional[int] = None
    sers_mode: Optional[str] = None
    reporter: Optional[str] = None
    reporter_shift_cm1: Optional[float] = None
    ref_shift_cm1: Optional[float] = None
    kd_molar: Optional[float] = None
    kon_m_s: Optional[float] = None
    koff_s: Optional[float] = None
    ec50_molar: Optional[float] = None


# Canonical 22-Analyte Master Panel (TRD Section 2.2)
BIOMARKER_REGISTRY: List[BiomarkerSpecV1] = [
    # --- Zone 1 Electrochemistry (4 Analytes: Indices 0..3) ---
    BiomarkerSpecV1(0, "Glucose", "C", "Zone1_EC", "mmol/L", 0.18, 0.90, 3.9, 5.5, 16.0, 1e-3),
    BiomarkerSpecV1(1, "Lactate", "C", "Zone1_EC", "mmol/L", 0.09, 1.15, 0.5, 2.0, 12.0, 1e-3),
    BiomarkerSpecV1(2, "Beta_Hydroxybutyrate", "C", "Zone1_EC", "mmol/L", 0.10, 0.90, 0.05, 0.40, 5.0, 1e-3),
    BiomarkerSpecV1(3, "Extracellular_GSH", "D", "Zone1_EC", "umol/L", 0.31, 0.80, 2.0, 5.0, 8.0, 1e-6),

    # --- Stage 1 Reagentless UV-Vis-NIR + Auto-Fluorescence (3 Analytes: Indices 4..6) ---
    BiomarkerSpecV1(4, "Uric_Acid", "C", "Stage1_Optical", "umol/L", 0.17, 0.90, 150.0, 420.0, 700.0, 1e-6),
    BiomarkerSpecV1(5, "Tryptophan", "C", "Stage1_Optical", "umol/L", 0.20, 0.45, 45.0, 75.0, 90.0, 1e-6),
    BiomarkerSpecV1(6, "Non_Urate_TAC", "D", "Stage1_Optical", "umol/L", 0.25, 0.85, 800.0, 1600.0, 2200.0, 1e-6),

    # --- Stage 2 18-Spot 785 nm SERS Microarray (15 Active Analytes: Indices 7..21 -> Spots 1..15) ---
    # Spot 1 (idx 0): Insulin — Mode B Signal-ON Sandwich (10 pM VHH)
    BiomarkerSpecV1(7, "Insulin", "A", "Stage2_SERS", "uIU/mL", 5.81, 0.60, 2.6, 15.0, 150.0, 6e-12,
                    0, "MODE_B_SANDWICH", "4-MBA", 1078.0, 718.0, 1.0e-11, 2.0e6, 2.0e-5, 1.2e-11),
    # Spot 2 (idx 1): C-Peptide — Mode A Kinetic SERS (100 pM VHH/mAb, DTNB -> 630 cm^-1 ref)
    BiomarkerSpecV1(8, "C_Peptide", "A", "Stage2_SERS", "ng/mL", 3.02, 0.75, 0.8, 3.1, 12.0, 3.31e-10,
                    1, "MODE_A_HAIRPIN", "DTNB", 1335.0, 630.0, 1.0e-10, 1.0e6, 1.0e-4, None),
    # Spot 3 (idx 2): Free Cortisol — Mode A Hairpin (30 nM aptamer)
    BiomarkerSpecV1(9, "Free_Cortisol", "A", "Stage2_SERS", "nmol/L", 0.36, 0.08, 140.0, 550.0, 900.0, 1e-9,
                    2, "MODE_A_HAIRPIN", "4-MBA", 1078.0, 718.0, 3.0e-8, 1.0e5, 3.0e-3, None),
    # Spot 4 (idx 3): DHEA-S — Mode A Hairpin (500 nM aptamer)
    BiomarkerSpecV1(10, "DHEA_S", "A", "Stage2_SERS", "ug/dL", 0.37, 0.40, 65.0, 450.0, 750.0, 2.714e-8,
                    3, "MODE_A_HAIRPIN", "4-MBA", 1585.0, 718.0, 5.0e-7, 5.0e4, 2.5e-2, None),
    # Spot 5 (idx 4): Free Testosterone — Mode B Competitive/Sandwich
    BiomarkerSpecV1(11, "Free_Testosterone", "A", "Stage2_SERS", "pg/mL", 0.29, 0.90, 0.5, 4.2, 210.0, 3.467e-12,
                    4, "MODE_B_SANDWICH", "MGITC", 1178.0, 718.0, 5.0e-10, 2.0e5, 1.0e-4, 2.5e-12),
    # Spot 6 (idx 5): SHBG — Mode A Kinetic SERS (1.0 nM VHH, DTNB -> 630 cm^-1 ref)
    BiomarkerSpecV1(12, "SHBG", "A", "Stage2_SERS", "nmol/L", 90.0, 0.30, 18.0, 135.0, 250.0, 1e-9,
                    5, "MODE_A_HAIRPIN", "DTNB", 1335.0, 630.0, 1.0e-9, 5.0e5, 5.0e-4, None),
    # Spot 7 (idx 6): IL-6 — Mode B Signal-ON Sandwich (61H7 Fab)
    BiomarkerSpecV1(13, "IL_6", "B", "Stage2_SERS", "pg/mL", 21.0, 0.80, 0.5, 5.0, 200.0, 4.762e-14,
                    6, "MODE_B_SANDWICH", "4-MBA", 1078.0, 718.0, 4.8e-12, 5.0e6, 2.5e-5, 8.0e-14),
    # Spot 8 (idx 7): TNF-alpha — Mode B Signal-ON Sandwich (Ozoralizumab-class VHH, DTNB -> 630 cm^-1 ref)
    BiomarkerSpecV1(14, "TNF_Alpha", "B", "Stage2_SERS", "pg/mL", 51.0, 0.50, 0.6, 5.0, 80.0, 1.961e-14,
                    7, "MODE_B_SANDWICH", "DTNB", 1335.0, 630.0, 1.3e-10, 2.0e6, 2.6e-4, 1.5e-14),
    # Spot 9 (idx 8): IL-17A — Mode B Signal-ON Sandwich (Sonelokimab-class VHH)
    BiomarkerSpecV1(15, "IL_17A", "B", "Stage2_SERS", "pg/mL", 35.0, 0.55, 0.2, 3.0, 50.0, 2.857e-14,
                    8, "MODE_B_SANDWICH", "4-MBA", 1585.0, 718.0, 5.0e-11, 2.0e6, 1.0e-4, 1.5e-14),
    # Spot 10 (idx 9): hs-CRP — Mode A Dual-Site S49 SOMAmer (Kd1 = 5 nM, Kd2 = 80 nM; 2010 Huang barred)
    BiomarkerSpecV1(16, "hs_CRP", "B", "Stage2_SERS", "mg/L", 115.0, 0.26, 0.1, 3.0, 150.0, 8.696e-9,
                    9, "MODE_A_DUAL_SITE", "MGITC", 1178.0, 718.0, 5.0e-9, 5.0e5, 2.5e-3, None),
    # Spot 11 (idx 10): MMP-3 — Mode B Signal-ON Sandwich (100 pM VHH)
    BiomarkerSpecV1(17, "MMP_3", "B", "Stage2_SERS", "ng/mL", 54.0, 0.40, 17.3, 121.0, 500.0, 1.852e-11,
                    10, "MODE_B_SANDWICH", "4-MBA", 1078.0, 718.0, 1.0e-10, 1.0e6, 1.0e-4, 4.0e-11),
    # Spot 12 (idx 11): Serum Calprotectin (S100A8/A9) — Mode A Kinetic (10 nM VHH, DTNB -> 630 cm^-1 ref)
    BiomarkerSpecV1(18, "Calprotectin_S100A8_A9", "B", "Stage2_SERS", "ng/mL", 24.0, 0.60, 500.0, 2500.0, 12000.0, 4.167e-11,
                    11, "MODE_A_HAIRPIN", "DTNB", 1335.0, 630.0, 1.0e-8, 5.0e5, 5.0e-3, None),
    # Spot 13 (idx 12): ALT1 Mass Proxy — Mode B Signal-ON Sandwich (1.0 nM VHH)
    BiomarkerSpecV1(19, "ALT1_Proxy", "C", "Stage2_SERS", "ng/mL", 110.0, 0.25, 15.0, 60.0, 500.0, 9.091e-12,
                    12, "MODE_B_SANDWICH", "4-MBA", 1585.0, 718.0, 1.0e-9, 5.0e5, 5.0e-4, 1.8e-11),
    # Spot 14 (idx 13): L-Kynurenine (Migrated from Stage 1) — Mode A Hairpin (2.0 uM aptamer, t90 = 8.6 s)
    BiomarkerSpecV1(20, "Kynurenine", "C", "Stage2_SERS", "umol/L", 0.21, 0.85, 1.2, 2.6, 8.0, 1e-6,
                    13, "MODE_A_HAIRPIN", "4-MBA", 1078.0, 718.0, 2.0e-6, 1.0e5, 2.0e-1, None),
    # Spot 15 (idx 14): Extracellular NAD+/NADH (Migrated from Stage 1) — Mode B Enzymatic/SERS Well
    BiomarkerSpecV1(21, "Extracellular_NAD", "D", "Stage2_SERS", "umol/L", 0.66, 0.70, 0.44, 2.88, 5.0, 1e-6,
                    14, "MODE_B_SANDWICH", "MGITC", 1178.0, 718.0, 1.0e-7, 1.0e5, 1.0e-2, 9.0e-8),
]

BIOMARKER_NAMES: List[str] = [b.name for b in BIOMARKER_REGISTRY]
ISF_TO_PLASMA_RATIOS = np.array([b.isf_plasma_ratio for b in BIOMARKER_REGISTRY], dtype=np.float32)

# Clinical & Confounder Phenotype Distribution (10 Real-World Cohorts)
PHENOTYPE_PROBS: Dict[str, float] = {
    "HEALTHY_HOMEOSTATIC": 0.24,
    "PCOS_INSULIN_RESISTANT": 0.16,
    "PCOS_LEAN_REACTIVE_HYPO": 0.05,
    "RA_PRODROMAL_FLARE": 0.12,
    "RA_CRP_NORM_MMP3_ACTIVE": 0.05,
    "IBD_XENOBIOTIC_TRIGGER": 0.11,
    "SLE_CRP_PARADOX_FLARE": 0.06,
    "ACUTE_GOUT_URATE_PARADOX": 0.05,
    "MASLD_METABOLIC_LIVER": 0.06,
    "EXOGENOUS_CONFOUNDER_OR_RX": 0.10,
}


# ============================================================================
# 2. VECTORIZED CLINICAL & PRE/POST-MEAL COHORT GENERATOR
# ============================================================================

def generate_pre_post_meal_cohort(
    num_pairs: int,
    rng: np.random.Generator,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, np.ndarray]]:
    """
    Synthesizes paired Pre-Meal (t = -15m) and Post-Meal (t = +90m) plasma and
    compartment-sieved dermal ISF ground-truth concentrations across 10 clinical,
    metabolic, autoimmune, and exogenous confounder phenotypes.
    """
    n_total = num_pairs * 2
    pheno_keys = list(PHENOTYPE_PROBS.keys())
    pheno_weights = np.array([PHENOTYPE_PROBS[k] for k in pheno_keys], dtype=np.float64)
    pheno_weights /= pheno_weights.sum()

    pair_phenos = rng.choice(pheno_keys, size=num_pairs, p=pheno_weights)
    pair_sex = rng.choice(["F", "M"], size=num_pairs, p=[0.62, 0.38])
    # Force female sex on PCOS phenotypes
    is_pcos = np.isin(pair_phenos, ["PCOS_INSULIN_RESISTANT", "PCOS_LEAN_REACTIVE_HYPO"])
    pair_sex[is_pcos] = "F"

    c_plasma = np.zeros((n_total, 22), dtype=np.float32)
    curc_uM = np.zeros(n_total, dtype=np.float32)
    lipemia_idx = np.zeros(n_total, dtype=np.float32)

    pair_id_arr = np.repeat(np.arange(num_pairs, dtype=np.int64), 2)
    patient_id_arr = np.repeat(rng.integers(10000, 99999, size=num_pairs), 2)
    timepoint_arr = np.tile(np.array(["PRE_MEAL", "POST_MEAL_90M"]), num_pairs)
    pheno_arr = np.repeat(pair_phenos, 2)
    sex_arr = np.repeat(pair_sex, 2)
    meal_profile_arr = np.empty(n_total, dtype=object)
    ocr_burden_arr = np.zeros(n_total, dtype=np.float32)
    rx_mask_arr = np.empty(n_total, dtype=object)

    # Sample healthy fasting baselines vectorized
    lows = np.array([b.healthy_plasma_low for b in BIOMARKER_REGISTRY], dtype=np.float32)
    highs = np.array([b.healthy_plasma_high for b in BIOMARKER_REGISTRY], dtype=np.float32)
    pre_base = rng.uniform(lows, highs, size=(num_pairs, 22)).astype(np.float32)

    # Sex-specific baseline adjustments (Free-T, Uric Acid, MMP-3, ALT1, SHBG)
    is_male = pair_sex == "M"
    pre_base[is_male, 11] = rng.uniform(50.0, 210.0, size=np.sum(is_male))      # Male Free-T (pg/mL)
    pre_base[~is_male, 11] = rng.uniform(0.5, 3.8, size=np.sum(~is_male))      # Female Free-T (pg/mL)
    pre_base[is_male, 4] = rng.uniform(210.0, 420.0, size=np.sum(is_male))      # Male Uric Acid (umol/L)
    pre_base[~is_male, 4] = rng.uniform(155.0, 355.0, size=np.sum(~is_male))   # Female Uric Acid (umol/L)
    pre_base[is_male, 17] = rng.uniform(37.0, 120.0, size=np.sum(is_male))      # Male MMP-3 (ng/mL)
    pre_base[~is_male, 17] = rng.uniform(17.5, 58.0, size=np.sum(~is_male))    # Female MMP-3 (ng/mL)

    for p_i in range(num_pairs):
        ph = pair_phenos[p_i]
        pre = pre_base[p_i].copy()
        post = pre.copy()
        meal_name = "BALANCED_WHOLE_FOOD"
        burden = float(rng.uniform(0.0, 1.8))
        rx_flag = "NONE"
        post_curc = 0.0
        post_lip = float(rng.uniform(0.15, 0.45))

        # Standard healthy postprandial excursions (+90 min)
        post[0] = pre[0] * rng.uniform(1.12, 1.38)       # Glucose +12%..+38%
        post[1] = pre[1] * rng.uniform(1.10, 1.45)       # Lactate
        post[2] = pre[2] * rng.uniform(0.25, 0.55)       # BHB suppressed post-carb
        post[3] = pre[3] * rng.uniform(0.92, 1.05)       # GSH stable
        post[4] = pre[4] * rng.uniform(0.98, 1.06)       # Uric Acid stable
        post[5] = pre[5] * rng.uniform(1.02, 1.18)       # Dietary Trp slight bump
        post[6] = pre[6] * rng.uniform(1.03, 1.15)       # TAC slight rise
        post[7] = pre[7] * rng.uniform(2.5, 4.8)         # Insulin 2.5x..4.8x
        post[8] = pre[8] * rng.uniform(1.8, 3.2)         # C-Peptide
        post[9] = pre[9] * rng.uniform(0.80, 0.98)       # Cortisol circadian slope
        post[12] = pre[12] * rng.uniform(0.95, 1.02)     # SHBG stable
        post[13] = pre[13] * rng.uniform(1.05, 1.35)     # Mild meal IL-6

        if ph == "PCOS_INSULIN_RESISTANT":
            pre[7] = rng.uniform(14.0, 32.0)             # Elevated fasting insulin
            pre[11] = rng.uniform(4.5, 13.5)             # Elevated female Free-T
            pre[12] = rng.uniform(14.0, 29.0)            # Low SHBG (<30 nmol/L)
            pre[16] = rng.uniform(2.5, 6.5)              # Low-grade hs-CRP
            post = pre.copy()
            meal_name = "HIGH_GL_MALTODEXTRIN_SHAKE"
            burden = float(rng.uniform(4.5, 7.8))
            post[0] = pre[0] * rng.uniform(1.45, 1.95)
            post[1] = pre[1] * rng.uniform(1.30, 1.85)
            post[2] = pre[2] * rng.uniform(0.15, 0.35)
            post[7] = rng.uniform(65.0, 148.0)           # Severe postprandial hyperinsulinemia
            post[8] = rng.uniform(6.5, 11.8)             # C-Peptide surge
            post[11] = pre[11] * rng.uniform(1.15, 1.42) # Acute Free-T rise
            post[12] = pre[12] * rng.uniform(0.78, 0.90) # SHBG suppression
            post[13] = pre[13] * rng.uniform(1.35, 1.85)
            post_lip = float(rng.uniform(0.55, 0.95))

        elif ph == "PCOS_LEAN_REACTIVE_HYPO":
            pre[7] = rng.uniform(7.5, 15.0)
            pre[11] = rng.uniform(4.2, 10.5)
            pre[12] = rng.uniform(20.0, 38.0)
            post = pre.copy()
            meal_name = "REFINED_SYRUP_BEVERAGE"
            burden = float(rng.uniform(3.8, 6.5))
            post[0] = rng.uniform(2.6, 3.8)              # Late reactive hypoglycemia nadir <=3.0-4.1 mmol/L
            post[7] = rng.uniform(55.0, 115.0)
            post[8] = rng.uniform(5.8, 10.5)
            post[9] = pre[9] * rng.uniform(1.25, 1.65)   # Counter-regulatory Cortisol surge
            post[11] = pre[11] * rng.uniform(1.12, 1.35)

        elif ph == "RA_PRODROMAL_FLARE":
            pre[13] = rng.uniform(8.0, 24.0)             # Elevated IL-6
            pre[14] = rng.uniform(8.5, 22.0)             # Elevated TNF-alpha
            pre[15] = rng.uniform(3.5, 11.0)             # Elevated IL-17A
            pre[16] = rng.uniform(4.5, 18.0)             # Elevated hs-CRP
            pre[17] = rng.uniform(68.0, 240.0)           # Elevated synovial MMP-3
            pre[20] = rng.uniform(3.4, 5.8)              # Upregulated IDO1 Kynurenine
            pre[5] = rng.uniform(34.0, 52.0)             # Depleted Tryptophan
            pre[3] = rng.uniform(1.3, 2.4)               # Depleted GSH
            post = pre.copy()
            meal_name = "CURCUMIN_OMEGA3_NUTRACEUTICAL_MEAL"
            burden = float(rng.uniform(0.2, 2.0))
            post[0] = pre[0] * rng.uniform(1.15, 1.40)
            post[7] = pre[7] * rng.uniform(2.4, 4.2)
            post[13] = pre[13] * rng.uniform(1.20, 1.65) # Flare amplification
            post[14] = pre[14] * rng.uniform(1.15, 1.50)
            post[17] = pre[17] * rng.uniform(1.08, 1.30)
            post[20] = pre[20] * rng.uniform(1.15, 1.40)
            post[6] = pre[6] * rng.uniform(1.25, 1.55)
            post_curc = float(rng.uniform(0.35, 1.80))   # Absorbed curcuminoids (425 nm + FRET)

        elif ph == "RA_CRP_NORM_MMP3_ACTIVE":
            # Silent structural erosion: normal hs-CRP (<3 mg/L), elevated MMP-3 (>55 F / >130 M)
            pre[16] = rng.uniform(0.4, 2.4)
            pre[17] = rng.uniform(135.0, 360.0) if is_male[p_i] else rng.uniform(56.0, 195.0)
            pre[13] = rng.uniform(3.5, 9.5)
            pre[20] = rng.uniform(2.8, 4.4)
            post = pre.copy()
            meal_name = "STANDARD_MIXED_MEAL"
            post[0] = pre[0] * rng.uniform(1.15, 1.38)
            post[7] = pre[7] * rng.uniform(2.5, 4.4)
            post[17] = pre[17] * rng.uniform(1.05, 1.22)

        elif ph == "IBD_XENOBIOTIC_TRIGGER":
            pre[18] = rng.uniform(1200.0, 3800.0)        # Elevated Serum Calprotectin
            pre[15] = rng.uniform(3.2, 12.0)             # Th17 IL-17A
            pre[13] = rng.uniform(5.0, 16.0)
            pre[20] = rng.uniform(3.0, 5.2)
            post = pre.copy()
            meal_name = "CARRAGEENAN_PS80_CMC_PROCESSED_DRINK"
            burden = float(rng.uniform(7.2, 9.85))
            post[0] = pre[0] * rng.uniform(1.30, 1.75)
            post[7] = pre[7] * rng.uniform(3.2, 6.0)
            post[13] = pre[13] * rng.uniform(1.55, 2.40) # Postprandial mucosal IL-6 spike
            post[14] = pre[14] * rng.uniform(1.30, 1.95)
            post[15] = pre[15] * rng.uniform(1.40, 2.20)
            post[18] = pre[18] * rng.uniform(1.35, 2.10) # Calprotectin surge
            post[20] = pre[20] * rng.uniform(1.20, 1.55)

        elif ph == "SLE_CRP_PARADOX_FLARE":
            # BIO-GATE-01: High IL-6 + high IDO1 Kyn/Trp, but Type I IFN suppresses hs-CRP (<3.0 mg/L)
            pre[13] = rng.uniform(14.0, 48.0)
            pre[15] = rng.uniform(4.5, 16.0)
            pre[16] = rng.uniform(0.3, 2.8)              # Paradoxically low/normal hs-CRP
            pre[20] = rng.uniform(4.2, 7.6)
            pre[5] = rng.uniform(28.0, 46.0)
            pre[3] = rng.uniform(1.1, 2.1)
            post = pre.copy()
            meal_name = "BALANCED_WHOLE_FOOD"
            post[0] = pre[0] * rng.uniform(1.12, 1.35)
            post[7] = pre[7] * rng.uniform(2.4, 4.2)
            post[13] = pre[13] * rng.uniform(1.15, 1.45)
            post[20] = pre[20] * rng.uniform(1.10, 1.30)

        elif ph == "ACUTE_GOUT_URATE_PARADOX":
            # BIO-GATE-02: IL-6 uricosuria drops Uric Acid ~12% into normal band during acute flare
            pre[4] = rng.uniform(430.0, 640.0)           # Chronic hyperuricemic baseline
            pre[13] = rng.uniform(25.0, 110.0)           # Intense IL-6 flare
            pre[16] = rng.uniform(18.0, 85.0)            # Intense hs-CRP flare
            post = pre.copy()
            meal_name = "HIGH_PURINE_HFCS_MEAL"
            burden = float(rng.uniform(4.2, 7.0))
            post[4] = pre[4] * rng.uniform(0.82, 0.92)   # Paradoxical ~12% drop into 350-415 umol/L
            post[13] = pre[13] * rng.uniform(1.20, 1.60)
            post[16] = pre[16] * rng.uniform(1.15, 1.45)

        elif ph == "MASLD_METABOLIC_LIVER":
            pre[0] = rng.uniform(5.6, 7.4)               # Impaired fasting glucose
            pre[7] = rng.uniform(16.0, 36.0)             # Hyperinsulinemia
            pre[12] = rng.uniform(12.0, 26.0)            # Low SHBG (<30 nmol/L)
            pre[19] = rng.uniform(68.0, 280.0)           # Elevated ALT1 mass proxy
            pre[4] = rng.uniform(410.0, 560.0)           # Elevated Uric Acid
            post = pre.copy()
            meal_name = "HIGH_AGE_FRIED_PALMOLEIN_MEAL"
            burden = float(rng.uniform(5.5, 8.8))
            post[0] = pre[0] * rng.uniform(1.40, 1.85)
            post[7] = rng.uniform(70.0, 145.0)
            post[19] = pre[19] * rng.uniform(1.05, 1.18)
            post_lip = float(rng.uniform(0.80, 1.50))

        elif ph == "EXOGENOUS_CONFOUNDER_OR_RX":
            sub_type = rng.choice(["EXERCISE_MYOKINE", "ACUTE_TRAUMA_FEVER", "TOCILIZUMAB_RX", "PREDNISOLONE_RX"])
            rx_flag = str(sub_type)
            post = pre.copy()
            meal_name = "POST_WORKOUT_PROTEIN_DRINK" if sub_type == "EXERCISE_MYOKINE" else "STANDARD_MIXED_MEAL"
            if sub_type == "EXERCISE_MYOKINE":
                # RPE >= 7: Spikes IL-6 & Lactate while TNF-a, Kyn/Trp, MMP-3, Calprotectin stay flat
                post[1] = rng.uniform(4.2, 10.5)
                post[13] = pre[13] * rng.uniform(2.5, 4.8)
                post[9] = pre[9] * rng.uniform(1.20, 1.55)
            elif sub_type == "ACUTE_TRAUMA_FEVER":
                # Viral fever / ankle sprain: IL-6 & hs-CRP spike, Kyn/Trp & Calprotectin stay baseline
                pre[13] = rng.uniform(18.0, 65.0)
                pre[16] = rng.uniform(15.0, 60.0)
                post[13] = pre[13] * rng.uniform(1.10, 1.35)
                post[16] = pre[16] * rng.uniform(1.10, 1.30)
            elif sub_type == "TOCILIZUMAB_RX":
                # BIO-GATE-04: Suppressed hs-CRP (<0.5), paradoxically high free IL-6 (60-180 pg/mL)
                pre[16] = rng.uniform(0.1, 0.45)
                pre[13] = rng.uniform(65.0, 185.0)
                post[16] = pre[16] * rng.uniform(0.95, 1.05)
                post[13] = pre[13] * rng.uniform(1.02, 1.18)
            elif sub_type == "PREDNISOLONE_RX":
                # BIO-GATE-03: Suppressed cytokines, elevated Glucose/Insulin & MMP-3
                pre[13] = rng.uniform(0.6, 2.2)
                pre[14] = rng.uniform(0.8, 2.5)
                pre[17] = rng.uniform(75.0, 220.0)
                post[0] = pre[0] * rng.uniform(1.45, 1.90)
                post[7] = pre[7] * rng.uniform(3.5, 6.2)

        idx_pre = p_i * 2
        idx_post = idx_pre + 1
        c_plasma[idx_pre] = pre
        c_plasma[idx_post] = post
        meal_profile_arr[idx_pre] = "FASTING_BASELINE"
        meal_profile_arr[idx_post] = meal_name
        ocr_burden_arr[idx_pre] = 0.0
        ocr_burden_arr[idx_post] = round(burden, 2)
        rx_mask_arr[idx_pre] = rx_flag
        rx_mask_arr[idx_post] = rx_flag
        curc_uM[idx_post] = post_curc
        lipemia_idx[idx_pre] = float(rng.uniform(0.05, 0.25))
        lipemia_idx[idx_post] = post_lip

    c_isf = c_plasma * ISF_TO_PLASMA_RATIOS[np.newaxis, :]
    meta = {
        "pair_id": pair_id_arr,
        "patient_id": patient_id_arr,
        "timepoint": timepoint_arr,
        "phenotype": pheno_arr,
        "biological_sex": sex_arr,
        "meal_profile": meal_profile_arr,
        "ocr_mucosal_burden": ocr_burden_arr,
        "rx_mask_flag": rx_mask_arr,
        "curcuminoids_uM": curc_uM,
        "lipemia_index": lipemia_idx,
    }
    return c_plasma, c_isf, meta


# ============================================================================
# 3. VECTORIZED OPTO-FLUIDIC, ELECTROCHEMICAL & SERS FORWARD PHYSICS ENGINE
# ============================================================================

class ImmunoTraceV1DatasetSynthesizer:
    """
    Vectorized physical forward simulator implementing all frozen TRD v1.0
    biophysical, fluidic, optical, electrochemical, and SERS equations.
    """

    def __init__(self, hardware_rev: str = "A"):
        self.rev = hardware_rev.upper()
        if self.rev == "A":
            self.v_buffer_ul = 18.0
            self.pathlength_cm = 1.0
            self.has_10kda_mwco = False
        elif self.rev == "B":
            self.v_buffer_ul = 8.0
            self.pathlength_cm = 1.0
            self.has_10kda_mwco = True
        else:
            raise ValueError(f"Unsupported hardware_rev '{hardware_rev}'; expected 'A' or 'B'.")

        self.t_inc_s = 40.0
        self.auns_tip_radius_nm = 4.5
        self.d_closed_nm = 0.5
        self.d_open_nm = 2.0

        # Build physical Stage 1 molar extinction curves (M^-1 cm^-1)
        wl = STAGE1_WAVELENGTHS_NM
        self.eps_hsa = self._gauss(wl, 280.0, 10.5) * 35700.0 + self._gauss(wl, 260.0, 12.0) * 20350.0
        self.eps_uric = self._gauss(wl, 293.0, 11.5) * 12600.0 + self._gauss(wl, 280.0, 10.0) * 9200.0
        self.eps_trp = self._gauss(wl, 280.0, 10.0) * 5500.0
        self.eps_bili = self._gauss(wl, 460.0, 22.0) * 53846.0 + self._gauss(wl, 415.0, 16.0) * 14500.0
        self.eps_carot = (
            self._gauss(wl, 453.0, 18.0) * 139500.0
            + self._gauss(wl, 425.0, 15.0) * 95000.0
            + self._gauss(wl, 480.0, 16.0) * 118000.0
        )
        self.eps_ribo = self._gauss(wl, 445.0, 18.0) * 12500.0 + self._gauss(wl, 370.0, 18.0) * 10600.0
        self.eps_curc = self._gauss(wl, 428.0, 22.0) * 23800.0

        # Pure liquid water baseline decadic absorbance at 37.0 C (OMLC benchmark: A970 = 0.191 AU)
        self.abs_water_37c = (
            self._gauss(wl, 970.0, 22.0) * 0.191
            + self._gauss(wl, 900.0, 25.0) * 0.030
            + self._gauss(wl, 760.0, 20.0) * 0.011
        )

        # NIST SRM 2241 785 nm relative spectrometer throughput envelope across 400-1800 cm^-1
        wn_norm = (SERS_WAVENUMBERS - 400.0) / 1400.0
        self.nist_srm2241_curve = 1.08 - 0.34 * wn_norm - 0.12 * (wn_norm ** 2)

        # Precompute 2-column OMLC [HbO2, HHb] pseudoinverse across 6 Soret/Q bands
        self.hb_band_idx = np.array([5, 6, 7, 11, 12, 13], dtype=np.int64)  # 410, 415, 435, 535, 560, 585 nm
        E_hb_sub = np.column_stack([EPS_HBO2_25CH[self.hb_band_idx], EPS_HHB_25CH[self.hb_band_idx]])
        self.E_hb_pinv = np.linalg.pinv(E_hb_sub)

    @staticmethod
    def _gauss(x: np.ndarray, mu: float, sigma: float) -> np.ndarray:
        return np.exp(-0.5 * ((x - mu) / sigma) ** 2)

    @staticmethod
    def _lorentz(x: np.ndarray, x0: float, gamma: float) -> np.ndarray:
        return (gamma ** 2) / ((x - x0) ** 2 + gamma ** 2)

    def simulate_chunk(
        self,
        c_isf_chunk: np.ndarray,
        curc_uM: np.ndarray,
        lipemia_idx: np.ndarray,
        rng: np.random.Generator,
    ) -> Dict[str, np.ndarray]:
        """Simulates Zone 1, Stage 1, and Stage 2 outputs + noise augmentation for N samples."""
        N = c_isf_chunk.shape[0]

        # --------------------------------------------------------------------
        # A. SAMPLE VOLUME, DILUTION FACTOR, HEMOLYSIS & THERMAL NOISE
        # --------------------------------------------------------------------
        # Log-normal / skewed dermal ISF harvest centered around ~2.2 uL (range 0.5 - 5.0 uL)
        v_isf_ul = np.clip(rng.lognormal(mean=0.80, sigma=0.38, size=N), 0.50, 5.00).astype(np.float32)
        df_true = ((v_isf_ul + self.v_buffer_ul) / v_isf_ul).astype(np.float32)

        # Capillary micro-bleed contamination (% whole blood): 94% clean (<0.4%), 6% elevated (0.4-2.2%)
        is_bleed = rng.random(N) < 0.06
        hemolysis_pct = np.where(
            is_bleed,
            rng.uniform(0.40, 2.20, size=N),
            rng.exponential(scale=0.12, size=N),
        ).astype(np.float32)
        hemolysis_pct = np.clip(hemolysis_pct, 0.0, 3.0)
        blood_spo2 = np.clip(rng.normal(0.76, 0.08, size=N), 0.45, 0.98).astype(np.float32)

        # Peltier TEC chamber temperature (37.0 +/- 0.1 C) & rare micro-air-bubble event (1.5%)
        chamber_temp_c = rng.normal(37.0, 0.06, size=N).astype(np.float32)
        has_air_bubble = rng.random(N) < 0.015

        # Convert native ISF concentrations to diluted molarity inside the eluted plug
        molar_convs = np.array([b.molar_conv_from_unit for b in BIOMARKER_REGISTRY], dtype=np.float32)
        c_dil_molar = (c_isf_chunk * molar_convs[np.newaxis, :]) / df_true[:, np.newaxis]

        # --------------------------------------------------------------------
        # B. ZONE 1 ELECTROCHEMISTRY (AD5941BCPZ: Glucose, Lactate, BHB, GSH)
        # --------------------------------------------------------------------
        # RBC lysis contributes ~760 uM intracellular GSH per 100% blood
        rbc_gsh_spill_M = (hemolysis_pct / 100.0) * 760e-6 / df_true
        gsh_dil_M = c_dil_molar[:, 3] + rbc_gsh_spill_M

        temp_gain = 1.0 + 0.018 * (chamber_temp_c - 37.0)
        z1_slopes_uA_per_M = np.array([4200.0, 5800.0, 3900.0, 1.45e6], dtype=np.float32)
        z1_offsets_uA = np.array([0.08, 0.06, 0.04, 0.05], dtype=np.float32)
        z1_concs_M = np.column_stack([c_dil_molar[:, 0], c_dil_molar[:, 1], c_dil_molar[:, 2], gsh_dil_M])

        zone1_ec = (z1_concs_M * z1_slopes_uA_per_M[np.newaxis, :] + z1_offsets_uA[np.newaxis, :]) * temp_gain[:, np.newaxis]
        zone1_ec += rng.normal(0.0, 0.012, size=zone1_ec.shape).astype(np.float32)

        # --------------------------------------------------------------------
        # C. STAGE 1 MULTI-WAVELENGTH UV-VIS-NIR (25 CH) + AUTO-FLUOR (3 CH)
        # --------------------------------------------------------------------
        # Matrix HSA (~251.5 uM raw ISF; excluded by 10 kDa MWCO in Rev B)
        hsa_raw_M = rng.normal(251.5e-6, 14.0e-6, size=N).astype(np.float32)
        hsa_dil_M = (0.01 * hsa_raw_M / df_true) if self.has_10kda_mwco else (hsa_raw_M / df_true)

        # Whole blood = 2.326 mM Hb tetramer (150 g/L)
        hb_tot_dil_M = ((hemolysis_pct / 100.0) * 2.326e-3) / df_true
        if self.has_10kda_mwco:
            hb_tot_dil_M *= 0.01
        c_hbo2_M = hb_tot_dil_M * blood_spo2
        c_hhb_M = hb_tot_dil_M * (1.0 - blood_spo2)

        # Endogenous & dietary visible confounders (Bilirubin, Beta-Carotene, Riboflavin, Curcumin)
        bili_dil_M = rng.uniform(4.0e-6, 14.0e-6, size=N).astype(np.float32) * 0.38 / df_true
        carot_dil_M = rng.uniform(0.3e-6, 1.8e-6, size=N).astype(np.float32) * 0.50 / df_true
        ribo_dil_M = rng.uniform(0.08e-6, 0.35e-6, size=N).astype(np.float32) * 0.85 / df_true
        curc_dil_M = (curc_uM * 1e-6) / df_true

        c_uric_dil_M = c_dil_molar[:, 4]
        c_trp_dil_M = c_dil_molar[:, 5]

        # Beer-Lambert Absorbance (l = 1.0 cm)
        abs_clean = (
            np.outer(hsa_dil_M, self.eps_hsa)
            + np.outer(c_uric_dil_M, self.eps_uric)
            + np.outer(c_trp_dil_M, self.eps_trp)
            + np.outer(c_hbo2_M, EPS_HBO2_25CH)
            + np.outer(c_hhb_M, EPS_HHB_25CH)
            + np.outer(bili_dil_M, self.eps_bili)
            + np.outer(carot_dil_M, self.eps_carot)
            + np.outer(ribo_dil_M, self.eps_ribo)
            + np.outer(curc_dil_M, self.eps_curc)
        ) * self.pathlength_cm

        # Add 970 nm pure water baseline + thermal coefficient + air-bubble drop
        water_frac = (self.v_buffer_ul + 0.92 * v_isf_ul) / (self.v_buffer_ul + v_isf_ul)
        water_temp_scale = 1.0 + 0.0045 * (chamber_temp_c - 37.0)
        bubble_factor = np.where(has_air_bubble, rng.uniform(0.35, 0.65, size=N), 1.0).astype(np.float32)
        abs_water = np.outer(water_frac * water_temp_scale * bubble_factor, self.abs_water_37c)

        # Lipemic chylomicron Mie scattering baseline
        mie_scatter = np.outer(lipemia_idx * 0.028, (STAGE1_WAVELENGTHS_NM / 500.0) ** (-1.2))
        stage1_abs = (abs_clean + abs_water + mie_scatter).astype(np.float32)
        stage1_abs += rng.normal(0.0, 0.0015, size=stage1_abs.shape).astype(np.float32)

        # Compute 280 nm total absorbance & Lakowicz IFE factor
        a280_total = stage1_abs[:, 1].copy()
        ife_280 = np.power(10.0, 0.5 * a280_total).astype(np.float32)

        # Estimate hemolysis via 2-column OMLC [HbO2, HHb] least-squares unmixing across 6 bands
        abs_sub_bg = stage1_abs[:, self.hb_band_idx] - mie_scatter[:, self.hb_band_idx]
        est_hb_pair = abs_sub_bg @ self.E_hb_pinv.T
        est_hb_tot_M = np.maximum(0.0, est_hb_pair[:, 0] + est_hb_pair[:, 1])
        est_hemolysis_pct = ((est_hb_tot_M * df_true) / 2.326e-3 * 100.0).astype(np.float32)

        # Orthogonal 90-deg Auto-Fluorescence (Ch0: 280/348 Trp+HSA, Ch1: 340/460 NADH/AGE, Ch2: 365/480 Ribo)
        curc_fret_quench = 1.0 / (1.0 + 1.8e5 * curc_dil_M)
        f_ch0_intrinsic = (c_trp_dil_M * 5500.0 * 0.13 + hsa_dil_M * 35700.0 * 0.15 * curc_fret_quench) * 4.2
        f_ch1_intrinsic = (c_dil_molar[:, 21] * 0.25 * 6220.0 * 0.019 + lipemia_idx * 0.015) * 12.0
        f_ch2_intrinsic = (ribo_dil_M * 10600.0 * 0.24 + c_dil_molar[:, 20] * 4850.0 * 0.0009) * 8.5

        f_ch0_obs = f_ch0_intrinsic * np.power(10.0, -0.5 * stage1_abs[:, 1])
        f_ch1_obs = f_ch1_intrinsic * np.power(10.0, -0.5 * stage1_abs[:, 3])
        f_ch2_obs = f_ch2_intrinsic * np.power(10.0, -0.5 * stage1_abs[:, 4])

        stage1_fluor = np.column_stack([f_ch0_obs, f_ch1_obs, f_ch2_obs]).astype(np.float32)
        stage1_fluor += rng.normal(0.0, 0.0018, size=stage1_fluor.shape).astype(np.float32)

        # --------------------------------------------------------------------
        # D. STAGE 2 18-SPOT 785 nm AuNS SERS MICROARRAY (18 x 256 WAVENUMBERS)
        # --------------------------------------------------------------------
        sers_cube = np.zeros((N, 18, len(SERS_WAVENUMBERS)), dtype=np.float32)

        # Smooth polynomial auto-fluorescence background hum modulated by NIST SRM 2241
        wn_shift = (SERS_WAVENUMBERS - 520.0) / 680.0
        base_hum = 0.22 * np.exp(-(wn_shift ** 2)) * self.nist_srm2241_curve
        bg_amp = rng.normal(1.0, 0.06, size=(N, 1)).astype(np.float32)
        sers_bg = bg_amp * base_hum[np.newaxis, :]

        # AuNS tip-curvature electromagnetic decay factors: EF(d) ~ (a / (a + d))^12
        a_tip = self.auns_tip_radius_nm
        ef_closed = (a_tip / (a_tip + self.d_closed_nm)) ** 12
        ef_open = (a_tip / (a_tip + self.d_open_nm)) ** 12

        # 4-MBA pH microenvironment jitter (buffered pH 7.40 +/- 0.05)
        mba_ph_jitter = rng.normal(1.0, 0.025, size=N).astype(np.float32)
        laser_power_drift = rng.normal(1.0, 0.03, size=N).astype(np.float32)

        for b in BIOMARKER_REGISTRY[7:]:
            spot_i = b.sers_spot_idx
            assert spot_i is not None and b.reporter_shift_cm1 is not None and b.ref_shift_cm1 is not None
            c_dil = c_dil_molar[:, b.index]

            if b.sers_mode == "MODE_A_HAIRPIN":
                assert b.kd_molar is not None and b.kon_m_s is not None and b.koff_s is not None
                theta_eq = c_dil / (c_dil + b.kd_molar)
                f_eq = 1.0 - np.exp(-(b.kon_m_s * c_dil + b.koff_s) * self.t_inc_s)
                theta_40s = theta_eq * f_eq
                rel_ef = ((1.0 - theta_40s) * ef_closed + theta_40s * ef_open) / ef_closed
                rep_amp = 1.15 * rel_ef
            elif b.sers_mode == "MODE_A_DUAL_SITE":
                # S49 SOMAmer dual-site binding (Kd1 = 5.0 nM, Kd2 = 80.0 nM) for 12,065x hs-CRP span
                assert b.kon_m_s is not None and b.koff_s is not None
                theta_1 = c_dil / (c_dil + 5.0e-9)
                theta_2 = c_dil / (c_dil + 8.0e-8)
                f_eq = 1.0 - np.exp(-(b.kon_m_s * c_dil + b.koff_s) * self.t_inc_s)
                theta_40s = (0.55 * theta_1 + 0.45 * theta_2) * f_eq
                rel_ef = ((1.0 - theta_40s) * ef_closed + theta_40s * ef_open) / ef_closed
                rep_amp = 1.20 * rel_ef
            else:
                # Mode B Signal-ON 4PL Sandwich SERS for femtomolar/low-picomolar targets
                assert b.ec50_molar is not None
                hill_n = 1.05
                sig_on = 1.0 / (1.0 + np.power(b.ec50_molar / np.maximum(c_dil, 1e-18), hill_n))
                rep_amp = 0.04 + 1.25 * sig_on

            if b.reporter == "4-MBA":
                rep_amp = rep_amp * mba_ph_jitter

            rep_lor = self._lorentz(SERS_WAVENUMBERS, b.reporter_shift_cm1, 13.5) * self.nist_srm2241_curve
            ref_lor = self._lorentz(SERS_WAVENUMBERS, b.ref_shift_cm1, 12.0) * self.nist_srm2241_curve

            spot_spec = sers_bg + laser_power_drift[:, np.newaxis] * (
                np.outer(rep_amp, rep_lor) + 0.42 * ref_lor[np.newaxis, :]
            )
            # If DTNB spot, include native 716 cm^-1 DTNB band (demonstrating why ref moved to 630 cm^-1)
            if b.reporter == "DTNB":
                dtnb_716 = self._lorentz(SERS_WAVENUMBERS, 716.0, 11.0) * self.nist_srm2241_curve
                spot_spec += laser_power_drift[:, np.newaxis] * np.outer(0.28 * rep_amp, dtnb_716)

            sers_cube[:, spot_i, :] = spot_spec

        # Spot 16 (idx 15): Bare AuNS Fluorescence Background Control
        sers_cube[:, 15, :] = sers_bg
        # Spot 17 (idx 16): Non-Specific IgG Biofouling Control (1003 cm^-1 Phe ring mode)
        phe_1003 = self._lorentz(SERS_WAVENUMBERS, 1003.0, 12.0) * self.nist_srm2241_curve
        fouling_amp = rng.uniform(0.02, 0.09, size=N).astype(np.float32) * (1.0 if self.has_10kda_mwco else 1.8)
        sers_cube[:, 16, :] = sers_bg + laser_power_drift[:, np.newaxis] * np.outer(fouling_amp, phe_1003)

        # Spot 18 (idx 17): Na+ NaA43 DNAzyme Volume Clamp (Kd = 14.0 mM)
        na_raw_M = rng.normal(0.140, 0.0015, size=N).astype(np.float32)
        na_dil_M = na_raw_M / df_true
        na_theta = na_dil_M / (na_dil_M + 0.014)
        na_rel_ef = ((1.0 - na_theta) * ef_closed + na_theta * ef_open) / ef_closed
        na_1002 = self._lorentz(SERS_WAVENUMBERS, 1002.0, 12.5) * self.nist_srm2241_curve
        ref_630 = self._lorentz(SERS_WAVENUMBERS, 630.0, 12.0) * self.nist_srm2241_curve
        sers_cube[:, 17, :] = sers_bg + laser_power_drift[:, np.newaxis] * (
            np.outer(1.30 * na_rel_ef, na_1002) + 0.42 * ref_630[np.newaxis, :]
        )

        # Add CMOS readout + Poisson shot noise + rare cosmic ray spikes (0.5% of spots)
        shot_std = 0.0035 * np.sqrt(np.maximum(sers_cube, 0.01))
        sers_cube += rng.normal(0.0, shot_std).astype(np.float32)
        cosmic_mask = rng.random((N, 18)) < 0.005
        if np.any(cosmic_mask):
            c_n, c_s = np.where(cosmic_mask)
            c_bins = rng.integers(5, 250, size=len(c_n))
            sers_cube[c_n, c_s, c_bins] += rng.uniform(0.35, 1.40, size=len(c_n)).astype(np.float32)

        # --------------------------------------------------------------------
        # E. HARDWARE QC GATES (TRD Section 2.1 & 2.2)
        # --------------------------------------------------------------------
        qc_pass_vol = v_isf_ul >= 1.50
        qc_pass_hemo = est_hemolysis_pct < 1.00
        qc_pass_bubble = stage1_abs[:, 24] >= 0.145
        qc_overall_pass = qc_pass_vol & qc_pass_hemo & qc_pass_bubble

        return {
            "zone1_ec_uA": zone1_ec,
            "stage1_abs_25ch": stage1_abs,
            "stage1_fluor_3ch": stage1_fluor,
            "stage2_sers_18x256": sers_cube,
            "v_isf_ul": v_isf_ul,
            "df_true": df_true,
            "hemolysis_pct": hemolysis_pct,
            "est_hemolysis_pct": est_hemolysis_pct,
            "blood_spo2": blood_spo2,
            "chamber_temp_c": chamber_temp_c,
            "a280_total": a280_total,
            "ife_factor_280": ife_280,
            "qc_pass_vol": qc_pass_vol,
            "qc_pass_hemo": qc_pass_hemo,
            "qc_pass_bubble": qc_pass_bubble,
            "qc_overall_pass": qc_overall_pass,
        }


# ============================================================================
# 5. CHUNKED DATASET EXPORT, EXCEL WORKBOOK STREAMING & BIOPHYSICAL AUDIT
# ============================================================================

def compute_derived_clinical_indices(c_plasma: np.ndarray) -> Dict[str, np.ndarray]:
    """Computes key TRD v1.0 composite indices from plasma ground truth."""
    glu_mmol = c_plasma[:, 0]
    ins_uIU = c_plasma[:, 7]
    trp_uM = np.maximum(c_plasma[:, 5], 1e-3)
    kyn_uM = c_plasma[:, 20]
    return {
        "homa_ir": (glu_mmol * ins_uIU) / 22.5,
        "kyn_trp_x100": (kyn_uM / trp_uM) * 100.0,
    }


def extract_sers_spot_features(sers_cube: np.ndarray) -> Tuple[List[str], np.ndarray]:
    """
    Extracts compact, Excel-ready Stage 2 18-spot SERS peak & ratiometric
    features from the raw (N, 18, 256) Raman spectra:
      - 15 active analyte spots: baseline-subtracted reporter peak & Peak/Ref ratio
        (using the relocated 630 cm^-1 v(C-S)G ref on DTNB spots).
      - Spot 16: Bare AuNS auto-fluorescence baseline mean.
      - Spot 17: Non-Specific IgG biofouling net peak (1003 cm^-1).
      - Spot 18: Na+ NaA43 DNAzyme volume clamp (1002 cm^-1 / 630 cm^-1 ratio).
    """
    N = sers_cube.shape[0]
    bg_spot16 = sers_cube[:, 15, :]
    headers: List[str] = []
    cols: List[np.ndarray] = []

    def _local_peak(spec_2d: np.ndarray, target_cm1: float) -> np.ndarray:
        idx = int(np.argmin(np.abs(SERS_WAVENUMBERS - target_cm1)))
        lo = max(0, idx - 2)
        hi = min(len(SERS_WAVENUMBERS), idx + 3)
        return np.max(spec_2d[:, lo:hi], axis=1)

    for b in BIOMARKER_REGISTRY[7:]:
        spot_i = b.sers_spot_idx
        assert spot_i is not None and b.reporter_shift_cm1 is not None and b.ref_shift_cm1 is not None
        net_spot = np.maximum(0.0, sers_cube[:, spot_i, :] - bg_spot16)
        rep_pk = _local_peak(net_spot, b.reporter_shift_cm1)
        ref_pk = _local_peak(net_spot, b.ref_shift_cm1)
        ratio = rep_pk / np.maximum(ref_pk, 0.05)

        spot_tag = f"S{spot_i + 1:02d}_{b.name}"
        headers.extend([f"{spot_tag}_Peak", f"{spot_tag}_Ratio"])
        cols.extend([rep_pk, ratio])

    # Spot 16: Bare AuNS Auto-Fluorescence Background Mean (600-850 cm^-1)
    s16_bg_mean = np.mean(bg_spot16[:, 35:85], axis=1)
    # Spot 17: Non-Specific IgG Biofouling Net Peak (1003 cm^-1)
    s17_net = np.maximum(0.0, sers_cube[:, 16, :] - bg_spot16)
    s17_foul = _local_peak(s17_net, 1003.0)
    # Spot 18: Na+ NaA43 DNAzyme Volume Clamp (1002 / 630 cm^-1)
    s18_net = np.maximum(0.0, sers_cube[:, 17, :] - bg_spot16)
    s18_na_pk = _local_peak(s18_net, 1002.0)
    s18_ref_pk = _local_peak(s18_net, 630.0)
    s18_na_ratio = s18_na_pk / np.maximum(s18_ref_pk, 0.05)

    headers.extend([
        "S16_BareAuNS_BG_Mean",
        "S17_IgG_Fouling_1003",
        "S18_Na_DNAzyme_1002_Peak",
        "S18_Na_DNAzyme_Ratio",
    ])
    cols.extend([s16_bg_mean, s17_foul, s18_na_pk, s18_na_ratio])

    return headers, np.column_stack(cols).astype(np.float32)


def _excel_header_row(ws: object, titles: List[str]) -> List[object]:
    """Builds a dark-navy bold styled header row compatible with openpyxl write_only mode."""
    h_font = Font(bold=True, color="FFFFFF")
    h_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    styled_cells = []
    for title in titles:
        cell = WriteOnlyCell(ws, value=title)
        cell.font = h_font
        cell.fill = h_fill
        styled_cells.append(cell)
    return styled_cells


def generate_and_export_dataset(
    num_pairs: int = 6000,
    out_dir: str = "./immunotrace_dataset_v1_0",
    hardware_rev: str = "A",
    chunk_pairs: int = 1000,
    seed: int = 20261125,
    float16_sers: bool = False,
    export_format: str = "xlsx",
    excel_raw_sers_samples: int = 20,
) -> Dict[str, object]:
    """
    End-to-end generator for 10,000+ (default 12,000) Pre/Post-Meal multi-modal
    spectra with multi-sheet Excel (.xlsx) export, optional NPZ/HDF5 binary
    shards, CSV manifest, and JSON audit report.
    """
    t0 = time.perf_counter()
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(seed)
    synth = ImmunoTraceV1DatasetSynthesizer(hardware_rev=hardware_rev)

    want_excel = export_format in ("xlsx", "all")
    want_npz = export_format in ("npz", "all")
    want_h5 = export_format == "h5"

    n_total = num_pairs * 2
    print("=" * 92)
    print(f"IMMUNOTRACE TRD v1.0 SYNTHETIC DATASET GENERATOR (Hardware Rev {hardware_rev.upper()})")
    print(f"Target Size: {n_total:,} Spectra ({num_pairs:,} Pre/Post-Meal Pairs) | Format: {export_format.upper()}")
    print("=" * 92)

    # 1. Generate complete physiological cohort (Pre + Post-Meal ground truth)
    c_plasma_all, c_isf_all, meta = generate_pre_post_meal_cohort(num_pairs, rng)
    derived = compute_derived_clinical_indices(c_plasma_all)

    # Accumulators for biophysical audit
    audit_v_isf = np.empty(n_total, dtype=np.float32)
    audit_df = np.empty(n_total, dtype=np.float32)
    audit_hemo = np.empty(n_total, dtype=np.float32)
    audit_est_hemo = np.empty(n_total, dtype=np.float32)
    audit_a280 = np.empty(n_total, dtype=np.float32)
    audit_ife280 = np.empty(n_total, dtype=np.float32)
    audit_qc_vol = np.empty(n_total, dtype=bool)
    audit_qc_hemo = np.empty(n_total, dtype=bool)
    audit_qc_bub = np.empty(n_total, dtype=bool)
    audit_qc_all = np.empty(n_total, dtype=bool)

    shard_files: List[str] = []
    excel_path: Optional[Path] = None
    manifest_csv_path = out_path / "metadata_manifest.csv"

    # Optional streaming multi-sheet Excel (.xlsx) workbook setup
    wb = None
    ws_summary = ws_reg = ws_meta = ws_s1 = ws_s2 = ws_raw = None
    fallback_s1_csv = fallback_s2_csv = None
    s1_csv_writer = s2_csv_writer = None

    # Build column headers for Excel/CSV sheets
    csv_columns = [
        "sample_id", "pair_id", "patient_id", "timepoint", "phenotype",
        "biological_sex", "meal_profile", "ocr_mucosal_burden", "rx_mask_flag",
        "true_isf_vol_ul", "true_df", "true_hemolysis_pct", "est_hemolysis_pct",
        "blood_spo2", "chamber_temp_c", "a280_total", "ife_factor_280",
        "qc_pass_vol", "qc_pass_hemo", "qc_pass_bubble", "qc_overall_pass",
        "homa_ir", "kyn_trp_x100"
    ] + [f"isf_{n}" for n in BIOMARKER_NAMES]

    s1_columns = (
        ["sample_id", "pair_id", "timepoint", "phenotype", "qc_overall_pass",
         "Z1_Glucose_uA", "Z1_Lactate_uA", "Z1_BHB_uA", "Z1_GSH_uA"]
        + [f"S1_Abs_{int(wl)}nm" for wl in STAGE1_WAVELENGTHS_NM]
        + ["S1_Fluor_Ex280_Em348", "S1_Fluor_Ex340_Em460", "S1_Fluor_Ex365_Em480"]
    )
    s2_feature_headers, _ = extract_sers_spot_features(np.zeros((1, 18, 256), dtype=np.float32))
    s2_columns = ["sample_id", "pair_id", "timepoint", "phenotype", "qc_overall_pass"] + s2_feature_headers
    raw_sers_columns = (
        ["sample_id", "pair_id", "timepoint", "phenotype", "spot_num", "spot_label"]
        + [f"cm1_{int(round(w))}" for w in SERS_WAVENUMBERS]
    )
    spot_labels = [b.name for b in BIOMARKER_REGISTRY[7:]] + [
        "Bare_AuNS_BG", "IgG_Fouling_Ctrl", "Na_DNAzyme_VolClamp"
    ]

    if want_excel:
        if HAS_OPENPYXL:
            excel_path = out_path / f"IMMUNOTRACE_Rev{hardware_rev.upper()}_{n_total}_Spectra.xlsx"
            wb = openpyxl.Workbook(write_only=True)
            ws_summary = wb.create_sheet("Executive_Audit_Summary")
            ws_reg = wb.create_sheet("Biomarker_Registry_TRDv1")
            ws_meta = wb.create_sheet("Metadata_22_Analytes")
            ws_s1 = wb.create_sheet("Zone1_EC_Stage1_Optics")
            ws_s2 = wb.create_sheet("Stage2_18Spot_SERS_Peaks")
            ws_raw = wb.create_sheet("Sample_Raw_SERS_256bins")

            # Populate Biomarker Registry Sheet immediately
            reg_headers = [
                "Index", "Biomarker", "Pillar", "Channel_Group", "SERS_Spot",
                "Unit", "MW_kDa", "ISF_Plasma_Ratio", "Healthy_Low", "Healthy_High",
                "Path_Max", "Reporter", "Reporter_cm1", "Ref_cm1", "Kd_M", "EC50_M"
            ]
            ws_reg.append(_excel_header_row(ws_reg, reg_headers))
            for b in BIOMARKER_REGISTRY:
                ws_reg.append([
                    b.index, b.name, b.pillar, b.channel_group,
                    (b.sers_spot_idx + 1) if b.sers_spot_idx is not None else "N/A",
                    b.unit, b.mw_kda, b.isf_plasma_ratio, b.healthy_plasma_low,
                    b.healthy_plasma_high, b.path_plasma_max,
                    b.reporter or "N/A", b.reporter_shift_cm1 or "N/A",
                    b.ref_shift_cm1 or "N/A", b.kd_molar or "N/A", b.ec50_molar or "N/A"
                ])

            ws_meta.append(_excel_header_row(ws_meta, csv_columns))
            ws_s1.append(_excel_header_row(ws_s1, s1_columns))
            ws_s2.append(_excel_header_row(ws_s2, s2_columns))
            ws_raw.append(_excel_header_row(ws_raw, raw_sers_columns))
        else:
            print("[WARN] 'openpyxl' is not installed (run: pip install openpyxl).")
            print("       Falling back to Excel-compatible CSV spreadsheets for all tables.")
            fallback_s1_csv = open(out_path / "Zone1_EC_Stage1_Optics.csv", "w", newline="", encoding="utf-8")
            fallback_s2_csv = open(out_path / "Stage2_18Spot_SERS_Peaks.csv", "w", newline="", encoding="utf-8")
            s1_csv_writer = csv.writer(fallback_s1_csv)
            s2_csv_writer = csv.writer(fallback_s2_csv)
            s1_csv_writer.writerow(s1_columns)
            s2_csv_writer.writerow(s2_columns)

    # Optional single-file HDF5 handle
    h5_file = None
    if want_h5:
        if not HAS_H5PY:
            print("[WARN] h5py not installed; falling back cleanly to compressed NPZ shards.")
            want_h5 = False
            want_npz = True
        else:
            h5_path = out_path / f"immunotrace_rev{hardware_rev.lower()}_{n_total}.h5"
            h5_file = h5py.File(h5_path, "w")
            sers_dtype = "float16" if float16_sers else "float32"
            h5_file.create_dataset("zone1_ec_uA", shape=(n_total, 4), dtype="float32", compression="gzip")
            h5_file.create_dataset("stage1_abs_25ch", shape=(n_total, 25), dtype="float32", compression="gzip")
            h5_file.create_dataset("stage1_fluor_3ch", shape=(n_total, 3), dtype="float32", compression="gzip")
            h5_file.create_dataset("stage2_sers_18x256", shape=(n_total, 18, 256), dtype=sers_dtype, compression="gzip")
            h5_file.create_dataset("y_isf_22", shape=(n_total, 22), dtype="float32", compression="gzip")
            h5_file.create_dataset("y_plasma_22", shape=(n_total, 22), dtype="float32", compression="gzip")
            h5_file.create_dataset("v_isf_ul", shape=(n_total,), dtype="float32")
            h5_file.create_dataset("df_true", shape=(n_total,), dtype="float32")
            h5_file.create_dataset("hemolysis_pct", shape=(n_total,), dtype="float32")
            h5_file.create_dataset("qc_overall_pass", shape=(n_total,), dtype="bool")
            shard_files.append(h5_path.name)

    try:
        with open(manifest_csv_path, "w", newline="", encoding="utf-8") as csv_f:
            writer = csv.writer(csv_f)
            writer.writerow(csv_columns)

            chunk_samples = chunk_pairs * 2
            n_shards = math.ceil(n_total / chunk_samples)

            for shard_idx in range(n_shards):
                start = shard_idx * chunk_samples
                end = min(start + chunk_samples, n_total)
                sim_out = synth.simulate_chunk(
                    c_isf_chunk=c_isf_all[start:end],
                    curc_uM=meta["curcuminoids_uM"][start:end],
                    lipemia_idx=meta["lipemia_index"][start:end],
                    rng=rng,
                )

                # Store audit metrics
                audit_v_isf[start:end] = sim_out["v_isf_ul"]
                audit_df[start:end] = sim_out["df_true"]
                audit_hemo[start:end] = sim_out["hemolysis_pct"]
                audit_est_hemo[start:end] = sim_out["est_hemolysis_pct"]
                audit_a280[start:end] = sim_out["a280_total"]
                audit_ife280[start:end] = sim_out["ife_factor_280"]
                audit_qc_vol[start:end] = sim_out["qc_pass_vol"]
                audit_qc_hemo[start:end] = sim_out["qc_pass_hemo"]
                audit_qc_bub[start:end] = sim_out["qc_pass_bubble"]
                audit_qc_all[start:end] = sim_out["qc_overall_pass"]

                sers_arr = (
                    sim_out["stage2_sers_18x256"].astype(np.float16)
                    if float16_sers
                    else sim_out["stage2_sers_18x256"]
                )

                if want_h5 and h5_file is not None:
                    h5_file["zone1_ec_uA"][start:end] = sim_out["zone1_ec_uA"]
                    h5_file["stage1_abs_25ch"][start:end] = sim_out["stage1_abs_25ch"]
                    h5_file["stage1_fluor_3ch"][start:end] = sim_out["stage1_fluor_3ch"]
                    h5_file["stage2_sers_18x256"][start:end] = sers_arr
                    h5_file["y_isf_22"][start:end] = c_isf_all[start:end].astype(np.float32)
                    h5_file["y_plasma_22"][start:end] = c_plasma_all[start:end].astype(np.float32)
                    h5_file["v_isf_ul"][start:end] = sim_out["v_isf_ul"]
                    h5_file["df_true"][start:end] = sim_out["df_true"]
                    h5_file["hemolysis_pct"][start:end] = sim_out["hemolysis_pct"]
                    h5_file["qc_overall_pass"][start:end] = sim_out["qc_overall_pass"]
                if want_npz:
                    shard_name = f"immunotrace_rev{hardware_rev.lower()}_shard_{shard_idx:02d}.npz"
                    np.savez_compressed(
                        out_path / shard_name,
                        sample_ids=np.arange(start, end, dtype=np.int64),
                        pair_ids=meta["pair_id"][start:end],
                        is_post_meal=(meta["timepoint"][start:end] == "POST_MEAL_90M"),
                        zone1_ec_uA=sim_out["zone1_ec_uA"],
                        stage1_abs_25ch=sim_out["stage1_abs_25ch"],
                        stage1_fluor_3ch=sim_out["stage1_fluor_3ch"],
                        stage2_sers_18x256=sers_arr,
                        y_isf_22=c_isf_all[start:end].astype(np.float32),
                        y_plasma_22=c_plasma_all[start:end].astype(np.float32),
                        v_isf_ul=sim_out["v_isf_ul"],
                        df_true=sim_out["df_true"],
                        hemolysis_pct=sim_out["hemolysis_pct"],
                        blood_spo2=sim_out["blood_spo2"],
                        chamber_temp_c=sim_out["chamber_temp_c"],
                        qc_overall_pass=sim_out["qc_overall_pass"],
                    )
                    shard_files.append(shard_name)

                # Extract compact Stage 2 18-spot peak/ratio features if writing Excel or CSV fallback
                s2_feat_mat = None
                if want_excel:
                    _, s2_feat_mat = extract_sers_spot_features(sim_out["stage2_sers_18x256"])

                # Write CSV manifest + stream into Excel sheets row-by-row
                for local_i, global_i in enumerate(range(start, end)):
                    qc_ok = bool(sim_out["qc_overall_pass"][local_i])
                    pair_i = int(meta["pair_id"][global_i])
                    tp_str = str(meta["timepoint"][global_i])
                    ph_str = str(meta["phenotype"][global_i])

                    meta_row = [
                        global_i,
                        pair_i,
                        int(meta["patient_id"][global_i]),
                        tp_str,
                        ph_str,
                        str(meta["biological_sex"][global_i]),
                        str(meta["meal_profile"][global_i]),
                        round(float(meta["ocr_mucosal_burden"][global_i]), 2),
                        str(meta["rx_mask_flag"][global_i]),
                        round(float(sim_out["v_isf_ul"][local_i]), 3),
                        round(float(sim_out["df_true"][local_i]), 3),
                        round(float(sim_out["hemolysis_pct"][local_i]), 3),
                        round(float(sim_out["est_hemolysis_pct"][local_i]), 3),
                        round(float(sim_out["blood_spo2"][local_i]), 3),
                        round(float(sim_out["chamber_temp_c"][local_i]), 3),
                        round(float(sim_out["a280_total"][local_i]), 4),
                        round(float(sim_out["ife_factor_280"][local_i]), 3),
                        bool(sim_out["qc_pass_vol"][local_i]),
                        bool(sim_out["qc_pass_hemo"][local_i]),
                        bool(sim_out["qc_pass_bubble"][local_i]),
                        qc_ok,
                        round(float(derived["homa_ir"][global_i]), 3),
                        round(float(derived["kyn_trp_x100"][global_i]), 3),
                    ] + [round(float(v), 4) for v in c_isf_all[global_i]]
                    writer.writerow(meta_row)

                    if want_excel and s2_feat_mat is not None:
                        s1_row = (
                            [global_i, pair_i, tp_str, ph_str, qc_ok]
                            + [round(float(v), 4) for v in sim_out["zone1_ec_uA"][local_i]]
                            + [round(float(v), 5) for v in sim_out["stage1_abs_25ch"][local_i]]
                            + [round(float(v), 5) for v in sim_out["stage1_fluor_3ch"][local_i]]
                        )
                        s2_row = (
                            [global_i, pair_i, tp_str, ph_str, qc_ok]
                            + [round(float(v), 4) for v in s2_feat_mat[local_i]]
                        )
                        if wb is not None and ws_meta is not None and ws_s1 is not None and ws_s2 is not None:
                            ws_meta.append(meta_row)
                            ws_s1.append(s1_row)
                            ws_s2.append(s2_row)
                            # Export full 256-bin raw Raman curves for representative subset
                            if ws_raw is not None and global_i < excel_raw_sers_samples:
                                for sp_i in range(18):
                                    ws_raw.append(
                                        [global_i, pair_i, tp_str, ph_str, sp_i + 1, spot_labels[sp_i]]
                                        + [round(float(v), 4) for v in sim_out["stage2_sers_18x256"][local_i, sp_i]]
                                    )
                        elif s1_csv_writer is not None and s2_csv_writer is not None:
                            s1_csv_writer.writerow(s1_row)
                            s2_csv_writer.writerow(s2_row)

                print(f"  [Shard {shard_idx + 1:02d}/{n_shards:02d}] Synthesized samples {start:,}..{end - 1:,} "
                      f"(QC Pass: {sim_out['qc_overall_pass'].mean() * 100:.1f}%)")
    finally:
        if h5_file is not None:
            h5_file.close()
        if fallback_s1_csv is not None:
            fallback_s1_csv.close()
        if fallback_s2_csv is not None:
            fallback_s2_csv.close()

    # ------------------------------------------------------------------------
    # 2. COMPUTE BIOPHYSICAL AUDIT & FINALIZE EXCEL WORKBOOK + DATASET CARD
    # ------------------------------------------------------------------------
    elapsed_s = time.perf_counter() - t0

    # Phenotype breakdown & Pre->Post Insulin / IL-6 / Kyn-Trp median deltas
    pheno_summary = {}
    for ph in PHENOTYPE_PROBS:
        mask_pre = (meta["phenotype"] == ph) & (meta["timepoint"] == "PRE_MEAL")
        mask_post = (meta["phenotype"] == ph) & (meta["timepoint"] == "POST_MEAL_90M")
        count_pairs = int(np.sum(mask_pre))
        if count_pairs == 0:
            continue
        ins_delta = float(np.median((c_plasma_all[mask_post, 7] - c_plasma_all[mask_pre, 7]) / np.maximum(c_plasma_all[mask_pre, 7], 1e-3)) * 100.0)
        il6_delta = float(np.median((c_plasma_all[mask_post, 13] - c_plasma_all[mask_pre, 13]) / np.maximum(c_plasma_all[mask_pre, 13], 1e-3)) * 100.0)
        calpro_med = float(np.median(c_plasma_all[mask_post, 18]))
        kyn_trp_med = float(np.median(derived["kyn_trp_x100"][mask_post]))
        pheno_summary[ph] = {
            "num_pairs": count_pairs,
            "num_spectra": count_pairs * 2,
            "median_postprandial_insulin_delta_pct": round(ins_delta, 1),
            "median_postprandial_il6_delta_pct": round(il6_delta, 1),
            "median_postmeal_calprotectin_ng_mL": round(calpro_med, 1),
            "median_postmeal_kyn_trp_x100": round(kyn_trp_med, 2),
        }

    # Evaluate 2-Column OMLC Hb unmixing accuracy on non-bubble samples
    clean_hb_eval = audit_qc_bub & (audit_v_isf >= 1.50)
    hb_mae_pct = float(np.mean(np.abs(audit_est_hemo[clean_hb_eval] - audit_hemo[clean_hb_eval])))

    dataset_card = {
        "project": "IMMUNOTRACE",
        "trd_baseline": "IT-SYS-TRD-001 (Master System Architecture TRD v1.0)",
        "hardware_revision": f"Rev {hardware_rev.upper()} ({synth.v_buffer_ul:.1f} uL buffer, 10kDa MWCO={synth.has_10kda_mwco})",
        "total_spectra": n_total,
        "total_pre_post_pairs": num_pairs,
        "random_seed": seed,
        "generation_time_sec": round(elapsed_s, 2),
        "tensor_shapes_per_sample": {
            "zone1_ec_uA": [4],
            "stage1_abs_25ch": [25],
            "stage1_fluor_3ch": [3],
            "stage2_sers_18x256": [18, 256],
            "y_isf_22": [22],
        },
        "wavelength_grid_nm": STAGE1_WAVELENGTHS_NM.tolist(),
        "sers_wavenumber_bounds_cm1": [float(SERS_WAVENUMBERS[0]), float(SERS_WAVENUMBERS[-1]), 256],
        "biomarker_registry": [asdict(b) for b in BIOMARKER_REGISTRY],
        "physical_qc_audit": {
            "qc_pass_volume_ge_1_5uL_pct": round(float(audit_qc_vol.mean() * 100.0), 2),
            "qc_pass_hemolysis_lt_1pct_pct": round(float(audit_qc_hemo.mean() * 100.0), 2),
            "qc_pass_no_air_bubble_pct": round(float(audit_qc_bub.mean() * 100.0), 2),
            "qc_overall_pass_pct": round(float(audit_qc_all.mean() * 100.0), 2),
            "isf_volume_ul_p05_p50_p95": [round(float(x), 3) for x in np.percentile(audit_v_isf, [5, 50, 95])],
            "dilution_factor_p05_p50_p95": [round(float(x), 2) for x in np.percentile(audit_df, [5, 50, 95])],
            "a280_total_au_p50_p95": [round(float(x), 3) for x in np.percentile(audit_a280, [50, 95])],
            "lakowicz_ife_280_p50_p95": [round(float(x), 2) for x in np.percentile(audit_ife280, [50, 95])],
            "omlc_2col_hemolysis_mae_pct": round(hb_mae_pct, 4),
        },
        "clinical_phenotype_breakdown": pheno_summary,
        "exported_files": {
            "excel_workbook": excel_path.name if excel_path is not None else None,
            "manifest_csv": manifest_csv_path.name,
            "data_shards": shard_files,
        },
    }

    # Populate Tab 1 (Executive_Audit_Summary) and save .xlsx workbook
    if wb is not None and ws_summary is not None and excel_path is not None:
        ws_summary.append(_excel_header_row(ws_summary, ["IMMUNOTRACE TRD v1.0 Dataset Metric", "Value"]))
        audit_sec = dataset_card["physical_qc_audit"]
        summary_kv = [
            ("TRD Baseline", dataset_card["trd_baseline"]),
            ("Hardware Revision", dataset_card["hardware_revision"]),
            ("Total Spectra Generated", n_total),
            ("Total Pre/Post-Meal Pairs", num_pairs),
            ("Random Seed", seed),
            ("QC Overall Pass Rate (%)", audit_sec["qc_overall_pass_pct"]),
            ("QC Volume >= 1.5 uL Pass (%)", audit_sec["qc_pass_volume_ge_1_5uL_pct"]),
            ("QC Hemolysis < 1.0% Pass (%)", audit_sec["qc_pass_hemolysis_lt_1pct_pct"]),
            ("QC No Air Bubble Pass (%)", audit_sec["qc_pass_no_air_bubble_pct"]),
            ("ISF Volume P05 / P50 / P95 (uL)", str(audit_sec["isf_volume_ul_p05_p50_p95"])),
            ("Dilution Factor P05 / P50 / P95", str(audit_sec["dilution_factor_p05_p50_p95"])),
            ("280 nm Lakowicz IFE P50 / P95 (x)", str(audit_sec["lakowicz_ife_280_p50_p95"])),
            ("2-Col OMLC Hemolysis Unmixing MAE (%)", audit_sec["omlc_2col_hemolysis_mae_pct"]),
        ]
        for k, v in summary_kv:
            ws_summary.append([k, v])
        ws_summary.append([])
        ws_summary.append(_excel_header_row(ws_summary, [
            "Clinical Phenotype", "Pre/Post Pairs", "Total Spectra",
            "Median Post-Meal Insulin Delta (%)", "Median Post-Meal IL-6 Delta (%)",
            "Median Post-Meal Calprotectin (ng/mL)", "Median Post-Meal Kyn/Trp (x100)"
        ]))
        for ph_name, stats in pheno_summary.items():
            ws_summary.append([
                ph_name,
                stats["num_pairs"],
                stats["num_spectra"],
                stats["median_postprandial_insulin_delta_pct"],
                stats["median_postprandial_il6_delta_pct"],
                stats["median_postmeal_calprotectin_ng_mL"],
                stats["median_postmeal_kyn_trp_x100"],
            ])
        print(f"  [Excel] Writing multi-sheet workbook -> {excel_path.name} ...")
        wb.save(excel_path)
        elapsed_s = time.perf_counter() - t0
        dataset_card["generation_time_sec"] = round(elapsed_s, 2)

    card_path = out_path / "dataset_card_audit.json"
    with open(card_path, "w", encoding="utf-8") as jf:
        json.dump(dataset_card, jf, indent=2)

    print("-" * 92)
    print(f"COMPLETE in {elapsed_s:.2f}s -> Saved {n_total:,} spectra to: {out_path.resolve()}")
    if excel_path is not None:
        print(f"  • Excel Workbook (.xlsx): {excel_path.name} (6 structured sheets)")
    print(f"  • QC Overall Pass Rate  : {dataset_card['physical_qc_audit']['qc_overall_pass_pct']:.2f}% "
          f"(Vol>=1.5uL: {dataset_card['physical_qc_audit']['qc_pass_volume_ge_1_5uL_pct']:.1f}%, "
          f"Hemo<1%: {dataset_card['physical_qc_audit']['qc_pass_hemolysis_lt_1pct_pct']:.1f}%, "
          f"NoBubble: {dataset_card['physical_qc_audit']['qc_pass_no_air_bubble_pct']:.1f}%)")
    print(f"  • ISF Vol [P05/P50/P95] : {dataset_card['physical_qc_audit']['isf_volume_ul_p05_p50_p95']} uL")
    print(f"  • 280 nm Lakowicz IFE   : Median {dataset_card['physical_qc_audit']['lakowicz_ife_280_p50_p95'][0]}x | "
          f"P95 {dataset_card['physical_qc_audit']['lakowicz_ife_280_p50_p95'][1]}x")
    print(f"  • 2-Col OMLC Hb Unmix   : MAE = {hb_mae_pct:.4f}% blood contamination")
    print(f"  • Audit Dataset Card    : {card_path.name}")
    print("=" * 92)
    return dataset_card


# ============================================================================
# 6. PYTORCH DATASET LOADER FOR DIRECT ImmunoTraceSpectralPINN TRAINING
# ============================================================================

if HAS_TORCH:
    class ImmunoTraceSpectralDataset(TorchDataset):
        """
        PyTorch Dataset adapter that loads exported IMMUNOTRACE NPZ shards
        with optional QC-pass filtering and log10 target scaling for Stage 2
        14-decade dynamic range stability (TRD ML-PINN-09).
        """

        def __init__(
            self,
            dataset_dir: str,
            only_qc_pass: bool = True,
            log10_targets: bool = True,
        ):
            self.dataset_dir = Path(dataset_dir)
            shard_paths = sorted(self.dataset_dir.glob("*.npz"))
            if not shard_paths:
                raise FileNotFoundError(f"No .npz shard files found in {self.dataset_dir}")

            z1_list, s1_abs_list, s1_fl_list, s2_list, y_list, df_list, qc_list = [], [], [], [], [], [], []
            for sp in shard_paths:
                with np.load(sp) as d:
                    mask = d["qc_overall_pass"] if only_qc_pass else np.ones(len(d["df_true"]), dtype=bool)
                    z1_list.append(d["zone1_ec_uA"][mask])
                    s1_abs_list.append(d["stage1_abs_25ch"][mask])
                    s1_fl_list.append(d["stage1_fluor_3ch"][mask])
                    s2_list.append(d["stage2_sers_18x256"][mask].astype(np.float32))
                    y_list.append(d["y_isf_22"][mask])
                    df_list.append(d["df_true"][mask])
                    qc_list.append(d["qc_overall_pass"][mask])

            self.zone1 = np.concatenate(z1_list, axis=0)
            self.stage1_abs = np.concatenate(s1_abs_list, axis=0)
            self.stage1_fluor = np.concatenate(s1_fl_list, axis=0)
            self.stage2_sers = np.concatenate(s2_list, axis=0)
            self.y_isf = np.concatenate(y_list, axis=0)
            self.df_true = np.concatenate(df_list, axis=0)
            self.qc_pass = np.concatenate(qc_list, axis=0)
            self.log10_targets = log10_targets

        def __len__(self) -> int:
            return len(self.df_true)

        def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
            y = self.y_isf[idx]
            if self.log10_targets:
                y = np.log10(np.maximum(y, 1e-6))
            return {
                "zone1_ec": torch.from_numpy(self.zone1[idx]),
                "stage1_abs": torch.from_numpy(self.stage1_abs[idx]),
                "stage1_fluor": torch.from_numpy(self.stage1_fluor[idx]),
                "stage2_sers": torch.from_numpy(self.stage2_sers[idx]),
                "y_isf_22": torch.from_numpy(y.astype(np.float32)),
                "df_true": torch.tensor(self.df_true[idx], dtype=torch.float32),
            }


# ============================================================================
# 7. CLI ENTRY POINT
# ============================================================================

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="IMMUNOTRACE TRD v1.0 — 10,000+ Multi-Wavelength & SERS Spectral Dataset Generator"
    )
    parser.add_argument(
        "--num-pairs", type=int, default=6000,
        help="Number of Pre/Post-Meal pairs to generate (default: 6000 pairs = 12,000 spectra)."
    )
    parser.add_argument(
        "--out-dir", type=str, default="./immunotrace_dataset_v1_0",
        help="Output directory for Excel workbook, shards, CSV manifest, and JSON audit card."
    )
    parser.add_argument(
        "--rev", type=str, choices=["A", "B"], default="A",
        help="Cartridge hardware revision: 'A' (18 uL buffer) or 'B' (8 uL buffer + 10 kDa MWCO)."
    )
    parser.add_argument(
        "--chunk-pairs", type=int, default=1000,
        help="Pairs per chunk/shard (default: 1000 pairs = 2000 spectra/chunk)."
    )
    parser.add_argument(
        "--format", type=str, choices=["xlsx", "npz", "h5", "all"], default="xlsx",
        help="Export format: 'xlsx' (Excel workbook, default), 'npz', 'h5', or 'all' (xlsx + npz)."
    )
    parser.add_argument(
        "--excel-raw-sers-samples", type=int, default=20,
        help="Number of samples whose full 18x256 raw Raman spectra are written to Excel Tab 6 (default: 20)."
    )
    parser.add_argument(
        "--float16-sers", action="store_true",
        help="Store 18x256 SERS cubes in float16 for NPZ/H5 shards to cut disk footprint by ~50%%."
    )
    parser.add_argument(
        "--seed", type=int, default=20261125,
        help="Deterministic NumPy RNG seed for IEC 62304 reproducibility."
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.num_pairs < 1:
        print("[ERROR] --num-pairs must be >= 1.", file=sys.stderr)
        sys.exit(1)
    try:
        generate_and_export_dataset(
            num_pairs=args.num_pairs,
            out_dir=args.out_dir,
            hardware_rev=args.rev,
            chunk_pairs=args.chunk_pairs,
            seed=args.seed,
            float16_sers=args.float16_sers,
            export_format=args.format,
            excel_raw_sers_samples=args.excel_raw_sers_samples,
        )
    except Exception as exc:
        print(f"[FATAL] Dataset synthesis failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()