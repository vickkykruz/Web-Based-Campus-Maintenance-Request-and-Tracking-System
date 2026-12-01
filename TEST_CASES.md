# Test Cases

Each test case below is automated in `tests/test_system.py` (the test name starts with the ID). Run `python -m pytest -v` to reproduce the results. A test passes only when the actual result matches the expected result.

## Functional tests

| ID | Function | Role | Input / action | Expected result |
|---|---|---|---|---|
| TC01 | Registration | Requester | Register with name, email, matric number, password | Account created as an inactive requester; password stored as a hash |
| TC02 | Login | Requester | Log in before verification | Login refused with "waiting for verification" message |
| TC03 | Account verification | Administrator | Verify a pending account, then user logs in | Login succeeds |
| TC04 | Login | Any | Correct email, wrong password | Login refused |
| TC05 | Registration | Requester | Register with an email already in use | Registration refused |
| TC06 | Submit request | Requester | Location, category and description | Request saved as Submitted with an MR- reference and a history entry |
| TC07 | Input validation | Requester | Missing location, description under 10 characters | Submission refused with a clear message |
| TC08 | Review and priority | HOD | Start review, set priority High | Status Under Review, then Prioritised with priority High |
| TC09 | Priority validation | HOD | Priority value not in the four levels | Refused; status unchanged |
| TC10 | Clarification | Requester | Resubmit a returned request with more detail | Status back to Submitted with the new description |
| TC11 | Rejection | HOD | Reject with no reason, then with a reason | First refused; second sets status to Rejected |
| TC12 | Assignment | HOD | Assign a prioritised request to an in-house worker | Status Assigned; worker recorded |
| TC13 | Assignment validation | HOD | Assign to a user who is not maintenance personnel | Refused; status unchanged |
| TC14 | Contractor work | Contractor | Resolve without, then with, the worker's name | First refused; second sets Resolved and records the worker |
| TC15 | Progress and resolution | Maintenance | Add a progress note, then resolve | Note recorded; status Resolved |
| TC16 | Confirmation and closure | Requester, HOD | Requester confirms fix; HOD closes | Status Closed |
| TC17 | Not fixed | Requester | Report that the fault remains | Status returns to Assigned |
| TC18 | Closure rule | HOD | Close before confirmation, within 7 days | Refused; status stays Resolved |
| TC19 | Closure rule | HOD | Close without confirmation, 7 days after resolution | Status Closed |
| TC20 | Status history | System | Inspect a completed request | All seven stages recorded, each with user and time |

## Access-control tests

| ID | Check | Role | Action | Expected result |
|---|---|---|---|---|
| AC01 | Login required | Not logged in | Open a request page | Redirected to login |
| AC02 | Role pages | Requester | Open HOD, admin, report and job pages | Access denied (403) |
| AC03 | Own requests only | Requester | Open another person's request | Access denied (403) |
| AC04 | HOD-only actions | Requester | Start review; close a request | Refused; status unchanged |
| AC05 | Department boundary | HOD (Physics) | Open or act on a Computer Science request | Access denied (403); status unchanged |
| AC06 | Department queue | HOD | View request queue | Only own department's requests listed |
| AC07 | Assigned jobs only | Maintenance | Open a job assigned to someone else | Access denied (403) |
| AC08 | No self-closure | Maintenance | Resolve, then try to close own job | Close refused; status stays Resolved |
| AC09 | Worker-only actions | HOD | Try to resolve a job | Refused; status unchanged |
| AC10 | CSRF protection | Any | Submit a form without the security token | Refused (400) |

## Report tests

| ID | Check | Role | Action | Expected result |
|---|---|---|---|---|
| RP01 | Department scope | HOD | Open reports | No requests from other departments |
| RP02 | Filter and export | Administrator | Export CSV filtered by Electrical | CSV contains only Electrical requests |
