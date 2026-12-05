"""Write fictional, offline demo offer samples to data/demo/."""
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "demo"
SAMPLES = {
    "clean_offer.txt": """Quillmere Analytics Limited\nInternship offer for a data analyst role.\nContact: hr@quillmere.example\nThe role includes a stipend and weekly mentoring. No payment is requested.\n""",
    "payment_demand.txt": """Quillmere Analytics Limited\nYou are selected for an internship. Pay a refundable registration fee of Rs 1200 to join.\nContact: hr@quillmere.example\n""",
    "spoofed_offer.eml": """From: Quillmere Hiring <hiring@quillmere.example>\nReply-To: fees@unrelated.example\nSubject: Internship offer\nAuthentication-Results: mx.example; spf=fail; dkim=fail; dmarc=fail\n\nYou are selected for the Quillmere Analytics internship. Pay Rs 1200 to confirm.\n""",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in SAMPLES.items():
        (OUT / name).write_text(content, encoding="utf-8")
    print(f"Wrote {len(SAMPLES)} fictional demo samples to {OUT}")


if __name__ == "__main__":
    main()
