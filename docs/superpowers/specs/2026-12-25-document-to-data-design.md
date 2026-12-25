# Document-to-data web app: short design

Status: draft, awaiting approval

## Intent
Turn invoices and receipts into checked spreadsheet rows, as a product people pay for.
First customer (proposed): small accounting firms that retype these by hand.

## Version 1
Flow: sign in, upload, review, export.

- Upload PDF, JPG or PNG files, several at once.
- Extract vendor, date, invoice number, currency, subtotal, tax and total.
- Review screen: document on the left, editable fields on the right.
  Uncertain values and totals that don't add up are highlighted.
- Export approved documents to Excel or CSV.

## Not in version 1
Line items, accounting software integrations, mobile app, custom templates,
handwriting, automated billing (invoice pilot users manually).
Text-to-speech and steganography are dropped.

## It fails if
- Checking a document takes as long as typing it.
- A wrong value looks correct and gets exported.
- One firm can see another firm's documents.

## Approaches to extraction
| Approach | For | Against |
|---|---|---|
| Tesseract plus our own parsing rules | No per-page fee, data stays with us | Rules break on new layouts |
| Cloud invoice service (AWS, Google or Azure) | Built for invoices and receipts | Per-page fee, documents go to a third party |
| Vision language model | Flexible across layouts | Can invent plausible values, per-use fee |

Pick (proposed): a cloud invoice service, behind one interface so it can be swapped.
Confirm it with the accuracy test below before building the app.

## Parts (proposed)
- Python web app (FastAPI) with plain server-rendered pages.
- PostgreSQL for accounts and extracted fields; private file storage for documents.
- Background worker so uploads don't wait on extraction.
- Every record belongs to one firm, and every query is limited to it.
- Encryption, a delete-document action and a stated retention period.

## Order of work
1. Interview about 10 firms. Continue only if at least 3 agree to a paid pilot.
2. Test 50 or more real documents, used with permission, on Tesseract and one
   cloud service. Measure the share of correct fields. Never commit these files.
3. Build version 1 with tests.
4. Run the pilots. Measure correction time per document and compare with typing.

## Open decisions
- Target country, which sets languages, tax fields and data protection rules.
- Accuracy needed to proceed (suggested: 95% of totals and dates correct).
- Which cloud service, and the price per page or per month.
