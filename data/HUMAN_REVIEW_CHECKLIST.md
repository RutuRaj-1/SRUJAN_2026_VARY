# JANSETU AI — Consolidated Human Review Checklist & Publishing Guide

Every curated `DRAFT` scheme and detailed workflow bundle remains unpublished (`REVIEWED_DISCOVERY=0`, `WORKFLOW_READY=0`) until an authorized human reviewer (`reviewer` or `admin` role) verifies official policy evidence and promotes approved JSON bundles into `data/reviewed/<domain>/`.

## Priority End-to-End Demonstration Journeys

1. **Journey 1 — Senior Citizen Pension (`social_welfare`):** `shravan-bal-seva-rajya-nivruttivetan-yojana` ([workflow](workflows/social_welfare_shravan_bal.json)) — 65+ Maharashtra pension with Tahsildar Income Certificate prerequisite resolution via Aaple Sarkar.
2. **Journey 2 — Student Scholarship (`education`):** `mahadbt-rajarshi-chhatrapati-shahu-maharaj-shikshan-shulkh-shishyavrutti` ([workflow](workflows/education_mahadbt_rcsm.json)) — Maharashtra technical tuition fee reimbursement with adaptive income/stream rules and conditional/alternative document resolution.

> **Emulator Isolation Notice:** Until human reviewer sign-off promotes reviewed records into `data/reviewed/`, interactive UI & Playwright E2E demos use explicitly prefixed `e2e_*` fixtures seeded exclusively into the local **Firestore Emulator** via [scripts/seed_e2e_emulator.py](../scripts/seed_e2e_emulator.py). `e2e_*` and synthetic records are strictly rejected from production catalogues.

## Mandatory Sign-Off Criteria Per Record

- [ ] **Official Source Reachable & Current:** Confirm latest government portal circular / GO PDF checksum matches extracted summary.
- [ ] **Jurisdiction & Beneficiary Scope:** Confirm Central vs. State (`MH`), individual vs. household vs. business/SHG, and exclusions.
- [ ] **Amounts, Deadlines & Fresh vs. Renewal:** Confirm exact INR caps, academic year / scheme validity dates, or explicit `null` when unpublished.
- [ ] **Workflow Integrity (for the 10 Workflow Bundles):** Verify typed AST rules, conditional `document_groups`, `prerequisite_services`, and ordered `application_steps`.
- [ ] **Independent Reviewer Metadata:** Populate `reviewer_id` (non-null, role `reviewer`/`admin`), `reviewed_at` UTC timestamp, `approval_state=APPROVED`, and verified live `checksum`.

## Controlled Promotion & Transactional Import Commands

```powershell
# 1. Place genuinely approved ReviewedCatalogueRecord files under data/reviewed/<domain>/
# 2. Validate cross-domain uniqueness, allowlists, schemas, and zero synthetic violations:
backend\.venv\Scripts\python.exe scripts\validate_catalogue.py

# 3. Dry-run import plan (zero Firestore writes):
backend\.venv\Scripts\python.exe scripts\import_catalogue.py --dry-run

# 4. Transactional idempotent import as authorized reviewer/admin (Firestore Emulator first):
firebase emulators:exec --only firestore --project demo-jansetu-ai "backend\.venv\Scripts\python.exe scripts\import_catalogue.py --execute --stats --check-freshness --role reviewer --operator-id reviewer_lead"
```

## Detailed 10 Workflows Review Queue

| Scheme ID | Domain | Workflow File | Rules | Doc Groups | Prereq Services | Steps | Approval State |
|---|---|---|---:|---:|---:|---:|---|
| `education_pm_usp_central_sector_scheme_of_scholarship_for__5ffc3d68` | `education` | `data/workflows/education_pm_usp_csss_workflow.json` | 1 | 4 | 2 | 5 | `[ ] PENDING HUMAN REVIEW` |
| `education_rajarshi_chhatrapati_shahu_maharaj_shikshan_shul_f8639606` | `education` | `data/workflows/education_mh_rcsm_shahu_fee_workflow.json` | 1 | 5 | 2 | 6 | `[ ] PENDING HUMAN REVIEW` |
| `energy_ev_pm_e_drive_scheme_ev_purchase_demand_incentives_7d5f54f3` | `energy` | `data/workflows/energy_ev_pm_edrive_workflow.json` | 1 | 3 | 2 | 4 | `[ ] PENDING HUMAN REVIEW` |
| `energy_ev_pm_surya_ghar_muft_bijli_yojana_993961ff` | `energy` | `data/workflows/energy_ev_pm_surya_ghar_workflow.json` | 1 | 4 | 1 | 5 | `[ ] PENDING HUMAN REVIEW` |
| `finance_banking_pradhan_mantri_jan_dhan_yojana_pmjdy_0ddcbf3b` | `finance` | `data/workflows/finance_banking_pm_jan_dhan_workflow.json` | 1 | 2 | 1 | 4 | `[ ] PENDING HUMAN REVIEW` |
| `finance_banking_pradhan_mantri_mudra_yojana_pmmy_shishu_kishor_t_d3d08bd0` | `finance` | `data/workflows/finance_banking_pm_mudra_workflow.json` | 1 | 4 | 2 | 4 | `[ ] PENDING HUMAN REVIEW` |
| `social_welfare_sanjay_gandhi_niradhar_anudan_yojana_4dcb9056` | `social` | `data/workflows/social_welfare_sanjay_gandhi_niradhar_workflow.json` | 1 | 2 | 2 | 3 | `[ ] PENDING HUMAN REVIEW` |
| `social_welfare_shravan_bal_seva_rajya_nivruttivetan_yojana_53e0bb29` | `social` | `data/workflows/social_welfare_shravan_bal_workflow.json` | 1 | 3 | 3 | 5 | `[ ] PENDING HUMAN REVIEW` |
| `women_empowerment_mukhyamantri_majhi_ladki_bahin_yojana_maharashtr_2f160b44` | `women` | `data/workflows/women_empowerment_ladki_bahin_workflow.json` | 1 | 4 | 2 | 5 | `[ ] PENDING HUMAN REVIEW` |
| `women_empowerment_pradhan_mantri_matru_vandana_yojana_pmmvy_2_0_mi_831b84d8` | `women` | `data/workflows/women_empowerment_pmmvy_workflow.json` | 1 | 3 | 3 | 5 | `[ ] PENDING HUMAN REVIEW` |

## All 100 Draft Schemes Checklist

| # | Domain | Scheme ID | Official Name | Source Probe | Reviewer Sign-Off |
|---:|---|---|---|---|---|
| 1 | `education` | `education_aicte_saksham_scholarship_scheme_for_specially_a_cdd4af10` | AICTE Saksham Scholarship Scheme for Specially-Abled Students | `REACHABLE_HTTP_200` | `[ ]` |
| 2 | `education` | `education_bharatratna_dr_babasaheb_ambedkar_swadhar_yojana_62f83ec1` | Bharatratna Dr. Babasaheb Ambedkar Swadhar Yojana (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 3 | `education` | `education_central_sector_interest_subsidy_scheme_csis_for__3a215119` | Central Sector Interest Subsidy Scheme (CSIS) for Education Loans | `REACHABLE_HTTP_200` | `[ ]` |
| 4 | `education` | `education_central_sector_scholarship_of_top_class_educatio_07576108` | Central Sector Scholarship of Top Class Education for SC Students | `REACHABLE_HTTP_200` | `[ ]` |
| 5 | `education` | `education_dr_panjabrao_deshmukh_vastigruh_nirvah_bhatta_yo_7dbd29fe` | Dr. Panjabrao Deshmukh Vastigruh Nirvah Bhatta Yojana (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 6 | `education` | `education_eklavya_scholarship_scheme_maharashtra_dhe_3be1a180` | Eklavya Scholarship Scheme (Maharashtra DHE) | `REACHABLE_HTTP_200` | `[ ]` |
| 7 | `education` | `education_government_of_india_post_matric_scholarship_for__f5ef16b3` | Government of India Post-Matric Scholarship for SC Students (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 8 | `education` | `education_national_fellowship_and_scholarship_for_higher_e_5c0c18e6` | National Fellowship and Scholarship for Higher Education of ST Students | `REACHABLE_HTTP_200` | `[ ]` |
| 9 | `education` | `education_national_means_cum_merit_scholarship_scheme_nmms_6cc3c29e` | National Means-cum-Merit Scholarship Scheme (NMMSS) | `REACHABLE_HTTP_200` | `[ ]` |
| 10 | `education` | `education_pandit_dindayal_upadhyay_swayam_yojana_maharasht_60d5c486` | Pandit Dindayal Upadhyay Swayam Yojana (Maharashtra) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 11 | `education` | `education_pm_usp_central_sector_scheme_of_scholarship_for__5ffc3d68` | PM-USP Central Sector Scheme of Scholarship for College and University Students (CSSS) | `REACHABLE_HTTP_200` | `[ ]` |
| 12 | `education` | `education_pm_yasasvi_pm_young_achievers_scholarship_award__4d1bd267` | PM YASASVI (PM Young Achievers Scholarship Award Scheme for Vibrant India) | `REACHABLE_HTTP_200` | `[ ]` |
| 13 | `education` | `education_post_matric_scholarship_scheme_government_of_ind_14f83646` | Post-Matric Scholarship Scheme (Government of India) for ST Students (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 14 | `education` | `education_post_matric_scholarship_to_obc_vjnt_sbc_students_b5ad4372` | Post-Matric Scholarship to OBC / VJNT / SBC Students (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 15 | `education` | `education_post_matric_tuition_fee_and_examination_fee_free_8237c535` | Post-Matric Tuition Fee and Examination Fee (Freeship) for SC Students (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 16 | `education` | `education_pradhan_mantri_vidyalaxmi_pm_vidyalaxmi_scheme_1e12649d` | Pradhan Mantri Vidyalaxmi (PM-Vidyalaxmi) Scheme | `REACHABLE_HTTP_200` | `[ ]` |
| 17 | `education` | `education_rajarshi_chhatrapati_shahu_maharaj_shikshan_shul_f8639606` | Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Scheme (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 18 | `education` | `education_scholarship_for_students_of_minority_communities_82294cfb` | Scholarship for Students of Minority Communities Pursuing Higher and Professional Courses (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 19 | `education` | `education_tuition_fee_exam_fee_for_tribal_students_freeshi_3f3818df` | Tuition Fee & Exam Fee for Tribal Students (Freeship, Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 20 | `education` | `education_tuition_fees_and_examination_fees_freeship_to_ob_87956bcf` | Tuition Fees and Examination Fees (Freeship) to OBC / VJNT / SBC Students (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 21 | `energy_ev` | `energy_ev_adeetie_scheme_energy_efficient_technologies_in__a1bbb589` | ADEETIE Scheme (Energy Efficient Technologies in MSMEs) | `REACHABLE_HTTP_200` | `[ ]` |
| 22 | `energy_ev` | `energy_ev_gobardhan_initiative_community_biogas_cbg_plants_75ddbb9a` | GOBARdhan Initiative (Community Biogas & CBG Plants) | `BLOCKED_POLICY_OR_ACCESS` | `[ ]` |
| 23 | `energy_ev` | `energy_ev_magel_tyala_saur_krushi_pump_yojana_maharashtra_08baf20d` | Magel Tyala Saur Krushi Pump Yojana (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 24 | `energy_ev` | `energy_ev_maharashtra_electric_vehicle_policy_2025_2030_pu_7d703fbb` | Maharashtra Electric Vehicle Policy (2025-2030) — Purchase, Road Tax & Toll Incentives | `REACHABLE_HTTP_200` | `[ ]` |
| 25 | `energy_ev` | `energy_ev_maharashtra_ev_policy_2025_2030_charging_station_00de5091` | Maharashtra EV Policy (2025-2030) — Charging Station VGF & Special EV Tariff | `REACHABLE_HTTP_200` | `[ ]` |
| 26 | `energy_ev` | `energy_ev_meda_save_energy_programme_financial_assistance__267dc7ea` | MEDA Save Energy Programme — Financial Assistance for Energy Audits | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 27 | `energy_ev` | `energy_ev_mnre_distributed_renewable_energy_dre_solar_cold_3c520ee5` | MNRE Distributed Renewable Energy (DRE) — Solar Cold Storage Support | `REACHABLE_HTTP_200` | `[ ]` |
| 28 | `energy_ev` | `energy_ev_mse_gift_scheme_msme_green_investment_financing__88466d11` | MSE-GIFT Scheme (MSME Green Investment & Financing for Transformation) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 29 | `energy_ev` | `energy_ev_mukhyamantri_baliraja_mofat_veej_yojana_maharash_e749f783` | Mukhyamantri Baliraja Mofat Veej Yojana (Maharashtra) | `REACHABLE_HTTP_200` | `[ ]` |
| 30 | `energy_ev` | `energy_ev_mukhyamantri_saur_krishi_vahini_yojana_2_0_mskvy_f591dca2` | Mukhyamantri Saur Krishi Vahini Yojana 2.0 (MSKVY 2.0) | `REACHABLE_HTTP_200` | `[ ]` |
| 31 | `energy_ev` | `energy_ev_national_biogas_programme_family_medium_size_bio_d2e54887` | National Biogas Programme (Family & Medium Size Biogas Plants) | `REACHABLE_HTTP_200` | `[ ]` |
| 32 | `energy_ev` | `energy_ev_national_efficient_cooking_programme_necp_b2a3c7fb` | National Efficient Cooking Programme (NECP) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 33 | `energy_ev` | `energy_ev_pm_e_drive_scheme_ev_purchase_demand_incentives_7d5f54f3` | PM E-DRIVE Scheme — EV Purchase Demand Incentives | `REACHABLE_HTTP_200` | `[ ]` |
| 34 | `energy_ev` | `energy_ev_pm_janman_new_solar_power_scheme_pvtg_tribal_hab_61e5d018` | PM-JANMAN New Solar Power Scheme (PVTG & Tribal Habitations) | `REACHABLE_HTTP_200` | `[ ]` |
| 35 | `energy_ev` | `energy_ev_pm_kusum_component_a_decentralized_solar_power_p_5b90ef3f` | PM-KUSUM Component A — Decentralized Solar Power Plants (500 kW to 2 MW) | `REACHABLE_HTTP_200` | `[ ]` |
| 36 | `energy_ev` | `energy_ev_pm_kusum_component_c_solarisation_of_grid_connec_f3f30c3c` | PM-KUSUM Component C — Solarisation of Grid-Connected Agri Pumps & Feeders | `REACHABLE_HTTP_200` | `[ ]` |
| 37 | `energy_ev` | `energy_ev_pm_surya_ghar_muft_bijli_yojana_993961ff` | PM Surya Ghar: Muft Bijli Yojana | `REACHABLE_HTTP_200` | `[ ]` |
| 38 | `energy_ev` | `energy_ev_pradhan_mantri_ujjwala_yojana_pmuy_ef04c8bf` | Pradhan Mantri Ujjwala Yojana (PMUY) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 39 | `energy_ev` | `energy_ev_smart_swayampurna_maharashtra_aawasiya_roof_top__fedd1a6a` | SMART (Swayampurna Maharashtra Aawasiya Roof Top) Solar Scheme | `REACHABLE_HTTP_200` | `[ ]` |
| 40 | `energy_ev` | `energy_ev_ujala_unnat_jyoti_by_affordable_leds_for_all_f3c3c1d6` | UJALA (Unnat Jyoti by Affordable LEDs for All) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 41 | `finance_banking` | `finance_banking_agriculture_infrastructure_fund_aif_8505ccc1` | Agriculture Infrastructure Fund (AIF) | `REACHABLE_HTTP_200` | `[ ]` |
| 42 | `finance_banking` | `finance_banking_annasaheb_patil_mahamandal_loan_interest_reimbur_a368b60d` | Annasaheb Patil Mahamandal Loan Interest Reimbursement Scheme (IR-I & IR-II) | `REACHABLE_HTTP_200` | `[ ]` |
| 43 | `finance_banking` | `finance_banking_atal_pension_yojana_apy_5fa89bc4` | Atal Pension Yojana (APY) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 44 | `finance_banking` | `finance_banking_chief_minister_s_employment_generation_programme_361e579c` | Chief Minister's Employment Generation Programme (CMEGP — Maharashtra) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 45 | `finance_banking` | `finance_banking_kisan_credit_card_kcc_modified_interest_subventi_5483b355` | Kisan Credit Card (KCC) & Modified Interest Subvention Scheme (MISS) | `REACHABLE_HTTP_200` | `[ ]` |
| 46 | `finance_banking` | `finance_banking_mpbcdc_direct_loan_seed_capital_schemes_maharash_41527e19` | MPBCDC Direct Loan & Seed Capital Schemes (Maharashtra) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 47 | `finance_banking` | `finance_banking_national_pension_system_nps_all_citizen_model_fee6548b` | National Pension System (NPS) — All Citizen Model | `BLOCKED_POLICY_OR_ACCESS` | `[ ]` |
| 48 | `finance_banking` | `finance_banking_nps_vatsalya_scheme_minor_pension_savings_accoun_37194dae` | NPS Vatsalya Scheme (Minor Pension Savings Account) | `BLOCKED_POLICY_OR_ACCESS` | `[ ]` |
| 49 | `finance_banking` | `finance_banking_pm_svanidhi_prime_minister_street_vendor_s_atman_1e95d0c3` | PM SVANidhi (Prime Minister Street Vendor's AtmaNirbhar Nidhi) | `REACHABLE_HTTP_200` | `[ ]` |
| 50 | `finance_banking` | `finance_banking_pm_vishwakarma_scheme_artisan_credit_enterprise__4931fa49` | PM Vishwakarma Scheme (Artisan Credit & Enterprise Support) | `REACHABLE_HTTP_200` | `[ ]` |
| 51 | `finance_banking` | `finance_banking_pmfme_pradhan_mantri_formalisation_of_micro_food_03d747db` | PMFME (Pradhan Mantri Formalisation of Micro Food Processing Enterprises) | `REACHABLE_HTTP_200` | `[ ]` |
| 52 | `finance_banking` | `finance_banking_pradhan_mantri_fasal_bima_yojana_pmfby_96101c67` | Pradhan Mantri Fasal Bima Yojana (PMFBY) | `REACHABLE_HTTP_200` | `[ ]` |
| 53 | `finance_banking` | `finance_banking_pradhan_mantri_jan_dhan_yojana_pmjdy_0ddcbf3b` | Pradhan Mantri Jan Dhan Yojana (PMJDY) | `REACHABLE_HTTP_200` | `[ ]` |
| 54 | `finance_banking` | `finance_banking_pradhan_mantri_jeevan_jyoti_bima_yojana_pmjjby_0ddce9f3` | Pradhan Mantri Jeevan Jyoti Bima Yojana (PMJJBY) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 55 | `finance_banking` | `finance_banking_pradhan_mantri_mudra_yojana_pmmy_shishu_kishor_t_d3d08bd0` | Pradhan Mantri MUDRA Yojana (PMMY — Shishu, Kishor, Tarun & Tarun Plus) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 56 | `finance_banking` | `finance_banking_pradhan_mantri_suraksha_bima_yojana_pmsby_584222cb` | Pradhan Mantri Suraksha Bima Yojana (PMSBY) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 57 | `finance_banking` | `finance_banking_prime_minister_s_employment_generation_programme_cd16b063` | Prime Minister's Employment Generation Programme (PMEGP) | `REACHABLE_HTTP_200` | `[ ]` |
| 58 | `finance_banking` | `finance_banking_public_provident_fund_ppf_949df7ab` | Public Provident Fund (PPF) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 59 | `finance_banking` | `finance_banking_senior_citizens_savings_scheme_scss_62c88daa` | Senior Citizens Savings Scheme (SCSS) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 60 | `finance_banking` | `finance_banking_stand_up_india_scheme_086aa3fb` | Stand-Up India Scheme | `REACHABLE_HTTP_200` | `[ ]` |
| 61 | `social_welfare` | `social_welfare_adip_scheme_assistance_to_disabled_persons_for_p_8dbf0269` | ADIP Scheme (Assistance to Disabled Persons for Purchase/Fitting of Aids/Appliances) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 62 | `social_welfare` | `social_welfare_annapurna_scheme_nsap_6d6f1b8a` | Annapurna Scheme (NSAP) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 63 | `social_welfare` | `social_welfare_antyodaya_anna_yojana_aay_pmgkay_free_foodgrains_aff77e4c` | Antyodaya Anna Yojana (AAY) & PMGKAY Free Foodgrains | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 64 | `social_welfare` | `social_welfare_atal_vayo_abhyuday_yojana_avyay_elderline_14567_59a76510` | Atal Vayo Abhyuday Yojana (AVYAY) & Elderline (14567) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 65 | `social_welfare` | `social_welfare_ayushman_bharat_vaya_vandana_card_ab_pm_jay_70_cca5d4ab` | Ayushman Bharat Vaya Vandana Card (AB PM-JAY 70+) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 66 | `social_welfare` | `social_welfare_indira_gandhi_national_disability_pension_scheme_3adbe4c6` | Indira Gandhi National Disability Pension Scheme (IGNDPS / PM Divyangjan Pension Yojana) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 67 | `social_welfare` | `social_welfare_indira_gandhi_national_old_age_pension_scheme_ig_f3759239` | Indira Gandhi National Old Age Pension Scheme (IGNOAPS / PM Vridhavastha Pension Yojana) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 68 | `social_welfare` | `social_welfare_indira_gandhi_national_widow_pension_scheme_ignw_fd2ad9f6` | Indira Gandhi National Widow Pension Scheme (IGNWPS / PM Vidhawa Pension Yojana) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 69 | `social_welfare` | `social_welfare_karmaveer_dadasaheb_gaikwad_sabalikaran_swabhima_9085ee29` | Karmaveer Dadasaheb Gaikwad Sabalikaran & Swabhiman Yojana | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 70 | `social_welfare` | `social_welfare_mahatma_jyotirao_phule_jan_arogya_yojana_mjpjay_4ffc787f` | Mahatma Jyotirao Phule Jan Arogya Yojana (MJPJAY) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 71 | `social_welfare` | `social_welfare_mukhyamantri_vayoshree_yojana_maharashtra_9caf4bf5` | Mukhyamantri Vayoshree Yojana (Maharashtra) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 72 | `social_welfare` | `social_welfare_national_family_benefit_scheme_nfbs_pm_parivar_l_50c109e3` | National Family Benefit Scheme (NFBS / PM Parivar Labh Yojana) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 73 | `social_welfare` | `social_welfare_niramaya_health_insurance_scheme_55e7ff0e` | Niramaya Health Insurance Scheme | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 74 | `social_welfare` | `social_welfare_pradhan_mantri_awaas_yojana_gramin_pmay_g_4b8e590c` | Pradhan Mantri Awaas Yojana - Gramin (PMAY-G) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 75 | `social_welfare` | `social_welfare_pradhan_mantri_awaas_yojana_urban_2_0_pmay_u_2_0_1790509a` | Pradhan Mantri Awaas Yojana - Urban 2.0 (PMAY-U 2.0) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 76 | `social_welfare` | `social_welfare_ramai_awas_yojana_maharashtra_21821afa` | Ramai Awas Yojana (Maharashtra) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 77 | `social_welfare` | `social_welfare_rashtriya_vayoshri_yojana_rvy_a72b685c` | Rashtriya Vayoshri Yojana (RVY) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 78 | `social_welfare` | `social_welfare_sanjay_gandhi_niradhar_anudan_yojana_4dcb9056` | Sanjay Gandhi Niradhar Anudan Yojana | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 79 | `social_welfare` | `social_welfare_shabari_awas_yojana_maharashtra_39219208` | Shabari Awas Yojana (Maharashtra) | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 80 | `social_welfare` | `social_welfare_shravan_bal_seva_rajya_nivruttivetan_yojana_53e0bb29` | Shravan Bal Seva Rajya Nivruttivetan Yojana | `PUBLIC_HTTP_CAPTURED` | `[ ]` |
| 81 | `women_empowerment` | `women_empowerment_aai_women_centric_tourism_policy_interest_reimbu_53c531c0` | Aai Women-Centric Tourism Policy — Interest Reimbursement Scheme (Maharashtra) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 82 | `women_empowerment` | `women_empowerment_janani_suraksha_yojana_jsy_8cd10dbd` | Janani Suraksha Yojana (JSY) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 83 | `women_empowerment` | `women_empowerment_lakhpati_didi_initiative_day_nrlm_women_shg_live_ddadc56f` | Lakhpati Didi Initiative (DAY-NRLM Women SHG Livelihood Scaling) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 84 | `women_empowerment` | `women_empowerment_lek_ladki_yojana_maharashtra_d878e90a` | Lek Ladki Yojana (Maharashtra) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 85 | `women_empowerment` | `women_empowerment_lic_bima_sakhi_yojana_mahila_career_agent_stipen_734d8fa5` | LIC Bima Sakhi Yojana (Mahila Career Agent Stipendiary Scheme) | `REACHABLE_HTTP_200` | `[ ]` |
| 86 | `women_empowerment` | `women_empowerment_maharashtra_pink_e_rickshaw_scheme_women_self_em_3a570e43` | Maharashtra Pink E-Rickshaw Scheme (Women Self-Employment) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 87 | `women_empowerment` | `women_empowerment_manodhairya_yojana_maharashtra_survivor_compensa_3471c586` | Manodhairya Yojana (Maharashtra Survivor Compensation & Rehabilitation) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 88 | `women_empowerment` | `women_empowerment_mukhyamantri_annapurna_yojana_maharashtra_3_free_5053420c` | Mukhyamantri Annapurna Yojana (Maharashtra 3 Free LPG Refills) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 89 | `women_empowerment` | `women_empowerment_mukhyamantri_majhi_ladki_bahin_yojana_maharashtr_2f160b44` | Mukhyamantri Majhi Ladki Bahin Yojana (Maharashtra) | `BLOCKED_POLICY_OR_ACCESS` | `[ ]` |
| 90 | `women_empowerment` | `women_empowerment_namo_drone_didi_scheme_central_sector_women_shg__d200027c` | Namo Drone Didi Scheme (Central Sector Women SHG Agri-Drone Scheme) | `REACHABLE_HTTP_200` | `[ ]` |
| 91 | `women_empowerment` | `women_empowerment_nav_tejaswini_maharashtra_rural_women_enterprise_dc213553` | Nav Tejaswini — Maharashtra Rural Women Enterprise Development Scheme (MAVIM) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 92 | `women_empowerment` | `women_empowerment_one_stop_centre_sakhi_mission_shakti_sambal_79d94069` | One Stop Centre (Sakhi — Mission Shakti Sambal) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 93 | `women_empowerment` | `women_empowerment_palna_national_creche_scheme_for_children_of_wor_1c100cd3` | Palna (National Creche Scheme for Children of Working Mothers) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 94 | `women_empowerment` | `women_empowerment_pradhan_mantri_matru_vandana_yojana_pmmvy_2_0_mi_831b84d8` | Pradhan Mantri Matru Vandana Yojana (PMMVY 2.0 — Mission Shakti) | `REACHABLE_HTTP_200` | `[ ]` |
| 95 | `women_empowerment` | `women_empowerment_punyashlok_ahilyadevi_holkar_women_startup_schem_d58de334` | Punyashlok Ahilyadevi Holkar Women Startup Scheme (Maharashtra MSInS) | `REACHABLE_HTTP_200` | `[ ]` |
| 96 | `women_empowerment` | `women_empowerment_sakhi_niwas_working_women_hostel_mission_shakti__750cb592` | Sakhi Niwas (Working Women Hostel — Mission Shakti Samarthya) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 97 | `women_empowerment` | `women_empowerment_sankalp_hub_for_empowerment_of_women_hew_mission_a623da84` | SANKALP: Hub for Empowerment of Women (HEW — Mission Shakti) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 98 | `women_empowerment` | `women_empowerment_shakti_sadan_integrated_relief_rehabilitation_ho_3bf7a3e7` | Shakti Sadan (Integrated Relief & Rehabilitation Home — Mission Shakti) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 99 | `women_empowerment` | `women_empowerment_sukanya_samriddhi_yojana_ssy_girl_child_small_sa_ddece54f` | Sukanya Samriddhi Yojana (SSY — Girl Child Small Savings Scheme) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
| 100 | `women_empowerment` | `women_empowerment_umed_maharashtra_state_rural_livelihoods_mission_f2157c03` | UMED — Maharashtra State Rural Livelihoods Mission (SHG Revolving & Community Investment Fund) | `INACCESSIBLE_OR_NETWORK_ERROR` | `[ ]` |
