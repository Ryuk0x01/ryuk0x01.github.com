---
title: "LeakyJar — CSRF on the Share Endpoint"
slug: "leaky-jar"
published: 2026-07-02
description: "Top 3 in the Intigriti June 2026 bonus challenge: a missing CSRF token on /share let an authenticated admin bot hand over its private recipe vault."
category: "CTF · Web"
tags: ["Intigriti", "CSRF", "Web security", "Access control"]
draft: false
---

## The challenge

LeakyJar was the June 2026 Intigriti bonus challenge. The goal was to read the administrator's secret recipe — and the flag inside it. I finished in the top three.

The application looked like a simple recipe platform: public recipes, a user directory, a private recipe box, and a report form that sent URLs to an administrator bot. There was no obvious injection point and nothing in the public pages worth attacking. The way in was a state-changing action that trusted the browser a little too much.

This is how I mapped the application, found an unprotected `/share` endpoint, and used the report bot to make the administrator share their vault with my account.

## Mapping the features

I started with the homepage and worked through every feature before trying anything.

- **Recipes** — public recipes.
- **Bakers** — the registered user list.
- **My Recipe Box** — a private vault for personal recipes.
- **Report a Recipe** — submit a URL for the administrator bot to review.

Public recipes and the user list were read-only, but the Bakers page turned out to be useful later: `/share` needs a valid target username. The only feature that changed state was the recipe box, which let an authenticated user store recipes and share the entire vault with another user.

![Homepage showing the main application features.](https://miro.medium.com/v2/resize:fit:1400/format:webp/1*SncFnMXoOWJCuny2meycNw.png)

That made the recipe box the natural place to look next.

## The share endpoint

**Share my Recipe Box** submits a normal HTML form: a `POST` to `/share`, with the target username as the only user-controlled value.

![The Recipe Box page, where a user stores and shares private recipes.](https://miro.medium.com/v2/resize:fit:1400/format:webp/1*WwgCXOvnWjm2pO237ForXg.png)

Two things stood out in the form source:

1. It contains no hidden fields — no anti-CSRF token, no nonce, no request identifier.
2. The action grants another user access to the owner's private vault.

At that stage the missing token was an observation, not a conclusion. Plenty of applications validate the request some other way. But it made `/share` the endpoint worth testing.

![The share form: a POST to /share with only the target username.](https://miro.medium.com/v2/resize:fit:1380/format:webp/1*ZqQ85HtMqO53zdNHxrpHUg.png)

## Forming the hypothesis

The application also had a built-in way to make an authenticated browser visit an attacker-controlled page: **Report a Recipe**. Submit a URL, and the administrator bot opens it while logged in.

Put together, the pieces suggested a standard CSRF chain:

> If the bot can be sent to a page I control, and `/share` accepts a cross-site `POST` based only on the session cookie, the administrator's browser will perform the share for me.

Nothing about that hypothesis had been proven yet. The next step was to check whether `/share` actually accepted the request from another origin.

![The /share request carries only the target username, with no request validation parameter.](https://miro.medium.com/v2/resize:fit:1400/format:webp/1*wLTPWQHM3vSx_Ueg37IJ2A.png)

## Building the page

I built a small HTML page that contained a form posting to `/share` with my username, plus a script that submitted it automatically when the page loaded. No clicks, no user interaction.

If the endpoint accepted cross-site requests, the administrator's browser would attach the session cookie on its own. From the server's perspective, the request would look like an action the administrator had chosen to take.

![The auto-submitting page used to trigger the cross-site POST.](https://miro.medium.com/v2/resize:fit:1400/format:webp/1*AnVa7q1u0gi5A9tnX1edbg.png)

## Delivering it

I hosted the page on a public server and submitted its URL through **Report a Recipe**. When the bot visited the URL, it rendered the page, and the script submitted the hidden form to `/share`.

Because the bot was already authenticated, the request carried its session. The application processed it as a legitimate share and granted my account access to the administrator's private recipe box.

![Submitting the attacker-controlled URL to the review bot.](https://miro.medium.com/v2/resize:fit:1400/format:webp/1*Ze2BcqycMjJH5dhHTjHVCw.png)

## Getting the flag

Back in **My Recipe Box**, the administrator's recipes appeared in the shared section. Among them was the **Master Baker's Secret Recipe**, which contained the flag.

![The administrator's vault now shared with the attacker account.](https://miro.medium.com/v2/resize:fit:1400/format:webp/1*IEMovOvc0USlh1z86R6XVQ.png)

```text
INTIGRITI{019ef404-1e44-7748-bdcf-ca7b12dbfee0}
```

## Root cause

`/share` is a sensitive state-changing action with no CSRF protection. It authenticates the request from the session cookie alone and never verifies that the request came from the application itself. Any page on the internet could therefore submit it on behalf of a logged-in user.

The report bot did not create the vulnerability — it removed the last obstacle. Without CSRF protection, an attacker only needs the victim's browser to load a page.

## Remediation

The usual layered defences apply, and more than one of them should be present:

- **Synchronizer tokens** — include a per-session, unpredictable token in the form and validate it on `POST`. A cross-site page cannot read it.
- **Origin and Referer checks** — reject state-changing requests whose origin is not the application. Treat missing headers as a rejection for sensitive actions.
- **SameSite cookies** — `SameSite=Lax` or `Strict` prevents the cookie from riding along on most cross-site form posts.
- **Confirmation for high-impact actions** — sharing an entire vault is not a one-click operation. A confirmation step, or a re-authentication prompt, limits accidental and forged shares.
- **Scope the share** — sharing a single recipe is a smaller primitive than sharing the whole box. Design the action to grant the minimum access required.

## Takeaways

- A missing CSRF token on a state-changing endpoint is worth chasing, especially when a bot or admin visits user-supplied URLs.
- The report feature was not the bug, but it was the delivery mechanism. Attack surface includes every place an authenticated browser can be pointed.
- A private vault is only private if the action that shares it verifies intent.
- CSRF defences belong on the server. Hiding the form or requiring a click in the UI does not stop a cross-site request.
