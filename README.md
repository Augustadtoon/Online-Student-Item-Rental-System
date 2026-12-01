
# Online Student Item Borrowing System

The Online School Item Borrowing Management System allows students and teachers to view available school items, check their availability, and submit borrowing requests online.

## Firebase authentication

The login screen supports Firebase Google sign-in and Firebase phone-number OTP sign-in. The verified Firebase account is linked to the existing local user record, so borrowing requests and roles continue to use the current SQLite database.

1. Create or open a project in the Firebase Console.
2. In **Authentication > Sign-in method**, enable **Google** and **Phone**.
3. In **Project settings > General**, create a Web app and copy its Web config.
4. In **Project settings > Service accounts**, generate a private key for the Firebase Admin SDK.
5. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in both the Web config values and service-account values.
6. Add `localhost` and your deployed domain under **Authentication > Settings > Authorized domains**.
7. Restart the app with `py -3.11 -m streamlit run app.py`.


The Google/phone browser component is disabled by default so deployments with restrictive proxies still load the login page. Set `FIREBASE_BROWSER_AUTH_ENABLED = "true"` in `.streamlit/secrets.toml` only when the deployment can load the Firebase and Streamlit component assets.

Phone sign-in requires a real phone number and Firebase's reCAPTCHA check. For production, configure Firebase's SMS region policy and use a billing-enabled Firebase project as required by Google's current phone-auth limits. Never commit `.streamlit/secrets.toml` or a service-account JSON key.
Fix Firebase component loading)
