---
title: "IDOR — A Practical Testing Methodology"
slug: "idor-methodology"
published: 2026-10-02
description: "How insecure direct object references work, where object references hide, a repeatable testing process, and a full PortSwigger Web Security Academy walkthrough."
category: "Web security"
tags: ["IDOR", "Access control", "PortSwigger", "Methodology"]
draft: false
---

## The bug behind the ID

An insecure direct object reference (IDOR) appears when an application takes a user-controlled value, uses it to fetch an internal object, and never checks whether the current user is allowed to see that object.

A typical request looks harmless:

```http
GET /my-account?id=123
```

If changing `123` returns someone else's account, the missing piece is not input validation. It is authorization. The identifier is only the handle; the vulnerability is the server trusting that handle without asking who is holding it.

That distinction matters in practice. A tester who only looks for sequential numbers will miss IDOR in UUIDs, slugs, filenames and JSON bodies. The question to keep asking is simpler: **when I change this reference, does the server still verify that the object belongs to me?**

## Authentication is not authorization

Authentication establishes identity. Authorization decides what that identity may touch.

```text
Username + password
        ↓
  authenticated as User A
        ↓
  may User A read object 124?
```

Both steps are necessary, and they fail in different ways. An application can have flawless login, MFA and session handling, and still return another user's invoice because the handler only checked `session != null`.

Consider:

```http
GET /api/users/123/profile
```

The server should verify two things: that the request is authenticated, and that the authenticated user is allowed to access the profile belonging to `123`. IDOR lives in the gap between them.

## What makes a reference insecure

Take two users:

```text
User A → object 123
User B → object 124
```

User A requests their own profile and receives it. Then they request:

```http
GET /api/users/124/profile
```

If that returns User B's private data, the handler authenticated the request but never checked ownership. In flow form:

```text
User A → GET /api/users/124
            ↓
      authenticated ✓
      authorized   ✗
            ↓
      User B's object
```

A correct handler adds the missing check:

```text
User A → GET /api/users/124
            ↓
   is User A allowed to access 124?
      ├── no  → 403 Forbidden
      └── yes → return object 124
```

### Numeric IDs are only one shape

IDOR is often introduced with `?id=123`, which makes it sound like a numbers problem. It is not. Object references appear as:

```http
GET /account?id=123
GET /invoice?id=456
GET /orders/789
GET /api/documents/42
GET /my-account?id=wiener
GET /api/users/550e8400-e29b-41d4-a716-446655440000
```

A UUID is harder to guess, but guessing is not the control. If the server returns the object to any authenticated user who supplies the UUID, the object is still exposed — it just takes one extra step to obtain the identifier, often from a leak, a shared link or another endpoint.

## Where to look

Any value that selects a server-side object is a candidate. In practice, these are the places worth checking on every engagement.

### URL and path parameters

```http
GET /profile?id=123
GET /invoice?id=456
GET /api/users/123
GET /api/orders/456
```

Change the value and compare the response. A different body, a redirect, or a different name in the page is a lead — not yet a finding.

### Request bodies and JSON APIs

State-changing requests deserve as much attention as reads:

```http
POST /api/update-profile
Content-Type: application/json

{
  "user_id": 123,
  "email": "test@example.com"
}
```

If the handler trusts `user_id` from the body, the same request with `124` may modify another account. Mobile apps and single-page frontends frequently send identifiers that never appear in the visible URL.

### Files and documents

```http
GET /download?file=invoice_123.pdf
GET /api/documents/123/download
```

File references are a common blind spot because the download handler is often written separately from the API and forgets the ownership check.

### Identifiers that do not look like IDs

Usernames, emails, order numbers, invoice numbers, filenames and API resource names all identify objects. The format tells you how to enumerate; it does not tell you whether authorization is enforced.

A quick grep through captured traffic for parameters such as `id`, `user`, `account`, `uid`, `order`, `invoice`, `document`, `file`, and JSON fields like `user_id` or `account_id` usually produces a shortlist within minutes.

## A testing methodology

Changing an ID and seeing a different response is not enough. The goal is to prove that an authorization boundary was crossed. A repeatable process:

### 1. Establish a baseline

Know exactly which account you are using and which objects belong to it — profile, orders, invoices, documents, messages. Capture each request that returns them. Without this baseline, a changed response proves nothing.

### 2. Capture requests through a proxy

Burp Suite or an equivalent proxy, with the browser or mobile client routed through it, exposes the identifiers that the UI hides. Browse the application normally first; the map is usually in the history.

### 3. Identify the reference

In `GET /api/users/123`, the reference is `123`. In `GET /my-account?id=wiener`, it is `wiener`. Note where it appears: query string, path, body, header, cookie, GraphQL variable.

### 4. Substitute a known object

Use an identifier you can attribute to a second account. Testing with a random value tells you whether the object exists; testing with a real object owned by someone else tells you whether authorization is missing. Two accounts you control make this clean and ethical.

### 5. Compare responses carefully

Look at status code, body, redirects and error text. A `200` with different data is interesting. A `403` is a control working. A `500` may still leak stack traces or partial records — check the body, not just the status.

### 6. Verify ownership

This is the step that turns an observation into a finding. Confirm that the object you received belongs to the other account and should not be visible to yours. A two-account setup is the strongest evidence:

```text
Account A owns object 123
Account B owns object 456

Authenticated as A:
GET /api/object/456
→ returns B's object
```

### 7. Try other methods

A resource may be protected on read and unprotected on write:

```http
GET    /api/orders/123
POST   /api/orders/123
PUT    /api/orders/123
PATCH  /api/orders/123
DELETE /api/orders/123
```

Test the operations that matter. Unauthorized deletion or modification is a different, often higher, severity than read-only exposure.

### 8. Follow the identifier everywhere

The same object is often reachable through several endpoints: a REST route, a GraphQL resolver, an export, a PDF generator, an admin preview. One protected handler does not mean the object is protected.

### 9. Confirm impact, then stop

Demonstrate the boundary violation with the minimum data necessary. The impact may be private information disclosure, account takeover through leaked credentials, modification or deletion of another user's data, or access to business records. Document what you actually proved, not what the endpoint might theoretically allow.

The whole loop:

```text
authenticate → map requests → find references
      → substitute → compare → verify ownership
      → test methods → confirm impact
```

## PortSwigger lab walkthrough

The Web Security Academy lab **Insecure direct object references** stores chat transcripts as text files and serves them from static URLs. The objective is to obtain `carlos`'s password and log in as them.

### Reading the transcript URL

The Live chat page lets a user send a message and then select **View transcript**. The transcript opens as a plain text file, linked directly by filename.

At that point the filename is the object reference. It is not a query parameter like `?id=5` — the application uses the filename itself to choose the resource. The transcript I created was served from a URL ending in something like `5.txt`.

### Changing the reference

The filenames were sequential, so I requested `1.txt` instead of my own transcript. The server returned a different conversation — one belonging to another user.

That transcript contained `carlos`'s credentials. Nothing else was needed: the endpoint accepted the filename from the URL, checked that the request was authenticated, and never checked that the transcript belonged to the requester.

### Logging in

With the credentials from the transcript, I logged in as `carlos` and completed the lab.

The root cause is ordinary: a user-controlled filename selected a file, and the handler had no notion of ownership. Changing `5.txt` to `1.txt` crossed the boundary. Unpredictable filenames would have made the identifier harder to guess, but would not have fixed the missing authorization check.

## Impact

What IDOR costs depends entirely on the object behind the reference:

- **Data exposure** — private messages, personal data, invoices, internal documents.
- **Account compromise** — credentials, reset tokens or session material exposed through another user's records.
- **Data tampering** — editing or deleting another user's orders, settings or content.
- **Business impact** — access to tenant data, pricing, contracts or operational records.

The lab is a clean example of escalation: a single transcript exposed credentials, and the credentials exposed the account.

## Remediation

Authorization has to be enforced on the server, on every request, for every object.

### Enforce ownership server-side

Before returning or modifying an object, check that the authenticated principal is allowed to access it. Do not infer permission from the fact that the client supplied the identifier, and do not rely on the UI hiding the link.

### Scope queries to the current user

Where the data model allows it, retrieve through the authenticated user's relationship rather than by a raw client-supplied key:

```sql
-- Fragile: trusts the identifier alone.
SELECT * FROM invoices WHERE id = :invoice_id;

-- Scoped: the object must belong to the current user.
SELECT * FROM invoices WHERE id = :invoice_id AND user_id = :current_user_id;
```

This pattern is simple and hard to bypass when applied consistently. It also fails closed: a wrong identifier returns nothing.

### Protect every route and method

The same object may be reachable through a REST endpoint, a GraphQL resolver, a download URL and an export job. Centralise the check, or verify each handler; a single unprotected path is enough.

### Do not treat unguessable IDs as authorization

UUIDs, signed URLs and hashes raise the cost of guessing. They do not replace an ownership check, and they leak through logs, referrers, shared links and APIs.

### Keep secrets out of user-visible objects

The lab's transcript contained a password. Chat logs, exports and attachments should not carry credentials or tokens in the first place; that limits the blast radius when an access control bug appears.

## Takeaways

- IDOR is an authorization failure, not an identifier-format problem.
- Numeric IDs, UUIDs, usernames and filenames are all references worth testing.
- A changed response is a lead; proof requires establishing that the object belongs to another user.
- Test reads and writes, and follow the same object across every endpoint that touches it.
- Server-side ownership checks — ideally enforced in the query itself — are the fix.

The habit that catches IDOR is simple: whenever an identifier appears in a request, ask who is allowed to use it, and then check whether the server actually agrees.
