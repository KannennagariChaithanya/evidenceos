"""Bundled sample corpus: multi-version policies with temporal changes + contradictions.
Facts here are the ground truth for the generated evaluation benchmark."""
from .ingestion import ingest

# (filename, effective_date, authority, text)
SAMPLE_DOCS = [
 ("remote_work_policy.md", "2025-01-01", 0.9, """# Remote Work Policy

## Eligibility
Employees in the Engineering department may work remotely for up to 2 days per week under the Remote Work Policy. Employees in the Sales department may work remotely for up to 1 day per week. New employees become eligible for remote work after 6 months of employment.

## Equipment
The company provides a laptop and a monitor allowance of 200 dollars for remote workers. The IT department is responsible for equipment support. Remote workers must use the company VPN for all internal systems.

## Approval
Remote work requests require approval from the employee manager. The Human Resources department is responsible for remote work policy administration.
"""),
 ("remote_work_policy.md", "2026-01-01", 0.9, """# Remote Work Policy

## Eligibility
Employees in the Engineering department may work remotely for up to 3 days per week under the Remote Work Policy. Employees in the Sales department may work remotely for up to 2 days per week. New employees become eligible for remote work after 3 months of employment.

## Equipment
The company provides a laptop and a monitor allowance of 300 dollars for remote workers. The IT department is responsible for equipment support. Remote workers must use the company VPN for all internal systems.

## Approval
Remote work requests require approval from the employee manager. The Human Resources department is responsible for remote work policy administration.
"""),
 ("remote_work_policy.md", "2027-01-01", 0.9, """# Remote Work Policy

## Eligibility
Employees in the Engineering department may work remotely for up to 4 days per week under the Remote Work Policy. Employees in the Sales department may work remotely for up to 2 days per week. New employees become eligible for remote work after 1 month of employment.

## Equipment
The company provides a laptop and a monitor allowance of 400 dollars for remote workers. The IT department is responsible for equipment support. Remote workers must use the company VPN for all internal systems.

## Approval
Remote work requests require approval from the employee manager. The Human Resources department is responsible for remote work policy administration.
"""),
 ("leave_policy.md", "2025-01-01", 0.9, """# Leave Policy

## Annual Leave
Employees receive 20 days of annual leave per year under the Leave Policy. Annual leave requests must be submitted 14 days in advance. Unused annual leave up to 5 days may be carried forward to the next year.

## Sick Leave
Employees receive 10 days of sick leave per year. A medical certificate is required for sick leave longer than 3 days. The Human Resources department is responsible for leave administration.
"""),
 ("leave_policy.md", "2026-06-01", 0.9, """# Leave Policy

## Annual Leave
Employees receive 25 days of annual leave per year under the Leave Policy. Annual leave requests must be submitted 7 days in advance. Unused annual leave up to 10 days may be carried forward to the next year.

## Sick Leave
Employees receive 12 days of sick leave per year. A medical certificate is required for sick leave longer than 2 days. The Human Resources department is responsible for leave administration.
"""),
 ("security_policy.md", "2026-01-01", 1.0, """# Security Policy

## Passwords
Passwords must be at least 12 characters long under the Security Policy. Passwords must be changed every 90 days. Multi factor authentication is required for all internal systems.

## Data Handling
Customer data must be encrypted at rest using AES 256 encryption. The Security department is responsible for security audits. Security incidents must be reported within 24 hours.

## Access Control
Access to production systems requires approval from the Security department. Access reviews are performed every 6 months.
"""),
 ("security_handbook.md", "2026-03-01", 0.6, """# Security Handbook

## Passwords
Passwords must be at least 8 characters long according to the Security Handbook. Passwords must be changed every 180 days. Multi factor authentication is recommended for internal systems.

## Data Handling
Customer data should be encrypted at rest. The Security department is responsible for security audits. Security incidents must be reported within 72 hours.
"""),
 ("expense_policy.md", "2026-01-01", 0.8, """# Expense Policy

## Travel
The daily meal allowance for business travel is 50 dollars under the Expense Policy. Hotel expenses are reimbursed up to 150 dollars per night. Flight bookings require approval for trips longer than 5 days.

## Submission
Expense reports must be submitted within 30 days of the expense. The Finance department is responsible for expense reimbursement. Receipts are required for expenses above 25 dollars.
"""),
 ("engineering_handbook.md", "2026-01-01", 0.7, """# Engineering Handbook

## Code Review
Every pull request requires approval from 2 reviewers under the Engineering Handbook. The Engineering department depends on the Platform team for deployment infrastructure. Code reviews must be completed within 2 days.

## Deployment
Production deployments happen on Tuesday and Thursday. The Platform team is responsible for deployment pipelines. Rollback procedures must be tested every 3 months.

## On Call
On call rotations last 1 week per engineer. The Engineering manager is responsible for on call scheduling.
"""),
 ("benefits_guide.md", "2026-01-01", 0.8, """# Benefits Guide

## Health Insurance
The company pays 80 percent of health insurance premiums under the Benefits Guide. Health insurance coverage begins on the first day of employment. Dependents may be added during open enrollment in November.

## Retirement
The company matches retirement contributions up to 5 percent of salary. Retirement plan enrollment is automatic after 90 days. The Finance department is responsible for retirement plan administration.
"""),
 ("data_retention_policy.md", "2025-01-01", 0.9, """# Data Retention Policy

## Retention Periods
Customer records are retained for 7 years under the Data Retention Policy. Employee records are retained for 5 years after departure. Backup copies are retained for 90 days.

## Deletion
Data deletion requests must be completed within 30 days. The Legal department is responsible for data retention compliance.
"""),
 ("data_retention_policy.md", "2027-01-01", 0.9, """# Data Retention Policy

## Retention Periods
Customer records are retained for 5 years under the Data Retention Policy. Employee records are retained for 3 years after departure. Backup copies are retained for 60 days.

## Deletion
Data deletion requests must be completed within 15 days. The Legal department is responsible for data retention compliance.
"""),
]

def seed_sample_corpus(store) -> list[dict]:
    out = []
    for filename, eff, authority, text in SAMPLE_DOCS:
        out.append(ingest(store, filename, text.encode(), effective_date=eff,
                          source="sample_corpus", authority=authority, strategy="contextual"))
    # a table document (multimodal/table-aware path)
    csv_text = ("department,headcount,budget_usd,location\n"
                "Engineering,120,2400000,Bangalore\n"
                "Sales,60,900000,Mumbai\n"
                "Human Resources,15,300000,Bangalore\n"
                "Finance,20,450000,Delhi\n")
    out.append(ingest(store, "department_budget.csv", csv_text.encode(),
                      effective_date="2026-01-01", source="sample_corpus", authority=0.8,
                      strategy="table_aware"))
    return out
