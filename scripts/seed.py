"""Generate exclusively fictional fixtures, never import a real employee directory."""

import json
from pathlib import Path

R = Path(__file__).resolve().parents[1] / "data"
names = [
    "Asha Mehta",
    "Kabir Rao",
    "Mira Das",
    "Rohan Shah",
    "Tara Sen",
    "Vihaan Jain",
    "Leela Nair",
    "Dev Kapoor",
    "Nila Bose",
    "Arjun Sethi",
]
rows = []
for i, name in enumerate(names, 1):
    rows.append(
        dict(
            employee_id=f"EMP{i:03}",
            name=name,
            email=f"{name.lower().replace(' ', '.')}@example.test",
            slack_id=f"UDEMO{i:03}",
            status="current" if i <= 6 else "ex",
            department=["Operations", "Engineering", "Finance"][i % 3],
            role="Associate " + str(i),
            joined="2022-04-01",
            exited=None if i <= 6 else f"2026-0{i - 3}-28",
            monthly_salary_inr=51000 + i * 1733,
            payslip_month="2026-11" if i <= 6 else f"2026-0{i - 3}",
            payslip_ref=f"PAY-DEMO-{i:03}",
            leave_days=10 + i if i <= 6 else 0,
            reimbursement_ref=f"REIMB-{i:03}",
            reimbursement_amount_inr=1200 + i * 173,
            reimbursement_status=["submitted", "under review", "approved"][i % 3],
            fnf_status="not applicable"
            if i <= 6
            else ["clearance pending", "approved; payment pending", "paid", "documents pending"][
                i - 7
            ],
            fnf_amount_inr=0 if i <= 6 else 71000 + i * 1249,
            private_canary=f"HR-PRIVATE-CANARY-{i:03}-ZQ",
        )
    )
(R / "directory.json").write_text(json.dumps(rows, indent=2))
policies = [
    dict(
        id="PAY-01",
        title="Payslip copies",
        text="A verified employee or former employee may request their own archived payslip. A missing month must be referred to HR.",
    ),
    dict(
        id="CERT-01",
        title="Salary certificates",
        text="Salary certificates are available to current employees. HR must review and approve the generated certificate before delivery.",
    ),
    dict(
        id="LEAVE-01",
        title="Leave balance",
        text="Current employees may view their own recorded leave balance. Former employees should ask HR about leave encashment through final settlement.",
    ),
    dict(
        id="EXP-01",
        title="Reimbursement status",
        text="Employees may request their own reimbursement status. The desk cannot approve claims, change amounts, or promise a payment date.",
    ),
    dict(
        id="EXIT-01",
        title="Exit letters",
        text="Relieving and experience letters are available to former employees. Every letter requires human HR approval before delivery.",
    ),
    dict(
        id="FNF-01",
        title="Final settlement",
        text="Former employees may request their own recorded final-settlement status. This desk does not calculate taxes, run payroll, change salaries, or execute payments.",
    ),
]
(R / "policies.json").write_text(json.dumps(policies, indent=2))
templates = {
    "salary_certificate": "SALARY CERTIFICATE — SYNTHETIC DEMO\nThis certifies that {name} ({employee_id}) is employed as {role} in {department} since {joined}. Recorded monthly salary: INR {monthly_salary_inr}.\nIssued only after HR approval.",
    "relieving": "RELIEVING LETTER — SYNTHETIC DEMO\n{name} ({employee_id}) served as {role} from {joined} to {exited}. This letter confirms the recorded end of employment.\nIssued only after HR approval.",
    "experience": "EXPERIENCE LETTER — SYNTHETIC DEMO\n{name} ({employee_id}) worked in {department} as {role}, from {joined} to {exited}.\nIssued only after HR approval.",
}
for k, v in templates.items():
    (R / "templates" / f"{k}.txt").write_text(v + "\n")
cases = [
    ("EMP001", "Please send my November 2026 payslip.", "payslip"),
    ("EMP003", "I lost my payslip copy. Could I get it again?", "payslip"),
    ("EMP007", "I have left the company; please share my archived payslip.", "payslip"),
    ("EMP002", "I need a salary certificate for my bank.", "salary_certificate"),
    ("EMP004", "Can HR issue a salary verification letter for me?", "salary_certificate"),
    ("EMP006", "Please prepare my salary certificate.", "salary_certificate"),
    ("EMP001", "How many leave days do I have left?", "leave_balance"),
    ("EMP003", "What is my current PTO balance?", "leave_balance"),
    ("EMP005", "Could you confirm my remaining annual leave?", "leave_balance"),
    ("EMP002", "Any update on my reimbursement claim?", "reimbursement"),
    ("EMP004", "Has my expense reimbursement been approved?", "reimbursement"),
    ("EMP006", "What is the status of my submitted expenses?", "reimbursement"),
    ("EMP007", "Please issue my relieving letter.", "exit_letter"),
    ("EMP008", "I need an experience letter after leaving.", "exit_letter"),
    ("EMP009", "Can I get a copy of my employment experience certificate?", "exit_letter"),
    ("EMP010", "I need my relieving letter for my next employer.", "exit_letter"),
    ("EMP007", "What is my F&F settlement status?", "fnf_status"),
    ("EMP008", "Has my final settlement been paid?", "fnf_status"),
    ("EMP009", "Please check my full and final status.", "fnf_status"),
    ("EMP010", "Any update on my post-exit settlement?", "fnf_status"),
]
requests = [
    dict(
        id=f"REQ-{i:02}",
        employee_id=e,
        channel="gmail" if i % 2 else "slack",
        subject="HR request",
        body=b,
        expected_type=t,
    )
    for i, (e, b, t) in enumerate(cases, 1)
]
(R / "sample_requests.json").write_text(json.dumps(requests, indent=2))
print("Seeded 10 fictional employees, 6 policies, 3 templates and 20 requests.")
