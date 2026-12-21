# DryLeaf evaluation walkthrough

Use the [PowerShell quick start](PASSWORD_RECOVERY.md#run-locally-on-windows) and keep the `demo` window running. This uses real local services and disposable data. Keep the inbox, passwords and browser address bar private when screen sharing.

1. Open the [login page](http://127.0.0.1:58103/login). Register a fresh buyer with a synthetic address ending in `@example.com`. Sign in and show the buyer dashboard. Keep this session open.
2. In another private browser window, select **Forgot password?** on the login page. Submit the same address. Show the generic confirmation and resend timer.
3. In [Mailpit](http://127.0.0.1:8025) find **Reset your DryLeaf password** for that buyer. Open the button privately. The reset form explains the 15-minute link and password rules. Demonstrate mismatching fields without revealing the entries.
4. Enter matching new values and select **Reset password**. Show the success message on the login page. Show the **Your DryLeaf password has been changed** notification in Mailpit.
5. Refresh the original dashboard. It now requires login. Demonstrate that the original password fails, then sign in with the new password and show the buyer dashboard.
6. Reopen the original email link and submit the form again. It displays **This link is no longer available**. Opening a link alone never consumes it.
7. Log out. Repeat with a fresh seller address and show the seller inventory dashboard. A reset changes no roles.
8. Press Enter in the launch window when finished. A new demo starts with a fresh schema. Keep only the sanitized screenshots for presentation.

## Optional live inbox

Follow the [Gmail walkthrough](GMAIL_SMTP_SETUP.md) using your own address and the Gmail demo page on port 58101. Keep the inbox private. Describe a message as received only after checking it.

## Two-minute presentation

Today I will show how a DryLeaf buyer or seller can recover access to an account. I start on the login page, select Forgot password and enter the registered email address. Everyone sees the same confirmation. This makes it harder to discover who has an account. The response tells us the request was accepted. We still need to check the inbox.

SMTP stands for Simple Mail Transfer Protocol. It carries outgoing email. During automated tests we use Mailpit, a local inbox that keeps test messages away from real people. For a live demonstration, Gmail can send both messages to my own approved address. I use a separate Google App Password that I can revoke. STARTTLS on port 587 encrypts the connection before the worker signs in.

A background worker handles delivery so the web page can respond while the mail server is busy. The link expires after fifteen minutes to limit the risk if someone copies it. PostgreSQL stores only a digest, so the stored value cannot be pasted into a browser to reset my password.

Now I enter the new password twice. PostgreSQL locks the account and commits the password update, link consumption, session version and notification job together. If a step fails, the transaction rolls back. The session version makes my previous JWT invalid, so I must sign in again. The change notification helps me spot an unexpected reset.

Our CI pipeline is configured to check the application, database and browser flow with isolated data. Gmail connections are mocked. Another team member can install the same dependencies, start their own Docker services and generate independent credentials. No one needs my passwords.

## Short technical explanation

- A random link is hard to guess. The 15-minute deadline limits how long someone with a copied email can use it.
- The database keeps a digest so a database reader cannot simply paste a stored value into the reset form. Argon2 makes checking guesses against a stolen password hash costly in memory and time.
- Each login has the account's current version. Reset increments that number so even an unexpired old session fails. This protects someone recovering a compromised account and leaves other accounts alone.
- A generic confirmation hides which addresses are registered. Rate limits reduce inbox flooding and repeated guesses.
- A worker sends email outside the HTTP request. Slow mail cannot delay the response or hold a database transaction open.
- The database locks one account and commits the change, single-use check and notification together. If part fails, the password and link remain as they were.
- The test database lets us exercise real locks, failed transactions and simultaneous requests without touching the evaluation marketplace.
