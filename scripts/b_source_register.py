"""Public source register, transcribed from the project's research audit (not re-verified in the build)."""
import csv
import io

from caseforflight.checkpoint import ROOT, atomic_write

# id | short description | how checked | status
ROWS = """
S1|Abu Dhabi Media Office: ADIO / LODD / 7X parcel trial, June 2025|SNIPPET|Verified (trial, not a licence)
S2|Abu Dhabi Mobility (ITC) cargo drone trial, September 2025|SNIPPET|Verified
S3|Etihad Cargo and LODD partnership, November 2025|No|Not re-checked
S4|WAM: PureLab and LODD blood-sample pilot, January 2026|No|Not re-checked
S5|LuLu and Keeta, September 2026|No|Partly verified
S6|Gulf Business: DSO office expansion, November 2026|No|Not re-checked
S7|DCAA and Keeta MoU; service resumption reporting|SNIPPET|Partly verified (release dated 2 September 2026)
S8|LODD and Aramex MoU, November 2025|No|Not re-checked
S9|Walmart delivery milestone, May 2026|SECONDARY|Partly verified (multi-provider count)
S10|Zipline milestones|SNIPPET|Superseded by later figure
S11|Zipline fact sheet|No|Not re-checked
S12|Wing, 2026|No|Not re-checked
S13|RTE: Manna|SNIPPET|Partly verified (company calls it a strategic pause)
S14|Irish Examiner, November 2026|No|Not re-checked
S15|FreightWaves: DHL Parcelcopter, 2021|No|Not re-checked
S16|Amazon Prime Air operations page|No|Not re-checked
S17|FAA NEPA page|No|Not re-checked
S18|Matternet S-1/A and 10-Q, August 2026|No|Not re-checked
S19|Matternet 8-K, May 2026|No|Not re-checked
S20|Retail Asia (China)|No|Not re-checked
S21|Skyports delivery page|No|Not re-checked
S22|Murray and Chu (2015), truck-and-drone routing|Bibliographic|Verified
S23|EJOR facility-location review, 2024|No|Not re-checked
S24|Stolaroff et al. (2018)|Bibliographic|Verified
S25|Rodrigues et al. (2021) data descriptor|Dataset API|Verified
S26|Rodrigues et al. (2022) energy model|No|Not re-checked
S27|Gao et al. (2021) and correction|No|Not re-checked
S28|Luo, Zhou and Lu (2026), Transportation Journal, doi:10.1002/tjo3.70035|SNIPPET|Partly verified (full text not read)
S29|Emirates SkyCargo and LODD MoU, November 2025|No|Not re-checked
S30|Abu Dhabi autonomous freight-truck pilot, February 2026|No|Not re-checked
S31|Gulf News: LODD Design Organisation Approval, December 2026|SNIPPET|Verified
S32|GCAA law index|No|Not re-checked
S33|GCAA unmanned aircraft registration page|No|Superseded (services moved to drones.gov.ae)
S34|Dubai Law 4/2020|No|Not re-checked
S35|GCAA Safety Decision 2026-03 Issue 03|FETCHED|Superseded (history incomplete on its own)
S36|Rodrigues code (Zenodo)|No|Not re-checked
S37|Murray formulation page|No|Not re-checked
S38|Geofabrik download catalogue|Attempted|Blocked at audit time; downloaded and MD5-verified during this build
S39|ERA5 time-series catalogue|FETCHED|Verified (not used in this build)
S40|NOAA Integrated Surface Database|Attempted|Inaccessible at audit time
S41|NASA POWER|Attempted|Inaccessible
S42|WorldPop|Attempted|Inaccessible; dropped
S43|Statistics Centre Abu Dhabi|No|Not re-checked
S44|AD Ports planner job posting|No|Not re-checked
S45|Etihad network planning job posting|No|Not re-checked
S46|Historical Etihad job posting (third party)|No|Not re-checked
S47|CMU KiltHub quadcopter dataset|FETCHED|Verified (not used)
S48|ERA5 full dataset documentation|No|Not re-checked
N1|GCAA Safety Decision 2026-03 Issue 01|SNIPPET|Added by audit
N2|Khaleej Times: GCAA ban, March 2026|SNIPPET|Added by audit
N3|dronesuae.com status page|SECONDARY|Added by audit
N4|skyknight.ae resumption report|SECONDARY|Added by audit
N5|uaeinform.com delisting report|SECONDARY|Added by audit
N6|Zawya and Gulf Business: Keeta resumption|SNIPPET|Added by audit
N7|Luo, Zhou and Lu (2026), JSDTL 11(1), doi:10.14254/jsdtl.2026.11-1.7|SNIPPET|Added by audit
N8|Avogadro et al. (2026), Transportation Research Procedia 95|SNIPPET|Added by audit
N9|Raghunatha et al. (2023), Scientific Reports, doi:10.1038/s41598-023-38922-z|SNIPPET|Added by audit
N10|Iowa Environmental Mesonet METAR archive|FETCHED|Primary weather source of this study
N11|Figshare API record 12683453|FETCHED|Added by audit
N12|Irish Times and Manna press release, June 2026|SNIPPET|Added by audit
N13|LODD Design Organisation Approval coverage|SNIPPET|Added by audit
N14|Gulf News: ITC trial, September 2025|SNIPPET|Added by audit
N15|Abu Dhabi supply-chain job postings|SNIPPET|Added by audit
"""
buf = io.StringIO()
w = csv.writer(buf, lineterminator="\n")
w.writerow(["id", "source", "how_checked", "status"])
w.writerows(line.split("|") for line in ROWS.strip().splitlines())
atomic_write(ROOT / "research" / "source_register.csv", buf.getvalue())
print(len(ROWS.strip().splitlines()), "sources")
