# User Guide

## 1. Start the application

Follow the installation instructions in the repository [README](../README.md). Start the FastAPI server and open `http://127.0.0.1:8000` in a browser.

## 2. Create an account

1. Open the sign-in page.
2. Choose **Create an account**.
3. Enter your full name, email address, password, and password confirmation.
4. Accept the terms and submit the form.
5. Open the verification email and enter the six-digit code on the email-verification screen.
6. If the code does not arrive, use the resend option after the waiting period.

An account must be email-verified before it can sign in. In local development, if SMTP is not configured, the application logs the verification code to the backend terminal. Production requires SMTP configuration.

## 3. Sign in

Enter the registered email and password. After successful sign-in, the dashboard opens. The application maintains the session using an HTTP-only cookie. Use **Sign out** when finished, especially on a shared device.

If you have forgotten your password, use the password-reset flow from the sign-in interface, request a reset code, and submit the code with a new password.

## 4. Make a crop-yield prediction

1. Open the **Dashboard** view.
2. Select an available agricultural **Region**.
3. Review the prefilled field and climate values for that region.
4. Keep the defaults or adjust the available inputs, such as soil type, temperature, rainfall, humidity, soil pH, nitrogen, phosphorus, potassium, fertilizer, and pesticide.
5. Keep each numeric value within the range accepted by the application. The backend derives these limits from the source dataset.
6. Select **Predict & compare crops**.
7. Review the recommended crop, predicted yield in `kg/ha`, and the ranked list of supported crops.

The prediction result is an estimate from the saved model. It is not a guarantee of actual yield.

## 5. Compare field-condition scenarios

Use the scenario comparison controls on the dashboard when you want to compare different combinations of region and input conditions.

1. Set the first scenario's region and inputs.
2. Choose **Compare field conditions** to save the current inputs as a scenario.
3. Change at least one input or the region.
4. Add another scenario.
5. Repeat if needed; the interface allows a maximum of four scenarios and requires at least two to compare.
6. Select the compare action to run the scenarios.
7. Review each scenario's recommended crop and the side-by-side crop-yield table.

Duplicate scenarios are not accepted. Each completed scenario prediction is saved separately in the signed-in user's history. If a later scenario fails, predictions that completed earlier in that comparison may already have been saved.

## 6. View prediction history

Open **History** from the application navigation. The page lists predictions saved for the signed-in account, including the region, recommended crop, predicted yield, and date. Expand **View saved inputs and ranking** to inspect the recorded inputs and crop ranking.

History is scoped to the current user; one user's history endpoint does not return another user's predictions.

## 7. Sign out

Choose **Sign out** from the navigation. The backend invalidates the current session and the browser returns to the sign-in screen.

## 8. Troubleshooting

| Problem | What to check |
|---|---|
| The page does not load | Confirm Uvicorn is running and open `http://127.0.0.1:8000`. |
| Model startup fails | Confirm all model and data files listed in the README exist at their expected paths. |
| Verification email is not received | Check SMTP configuration. In development without SMTP, inspect the backend terminal for the local verification code. |
| Sign-in is rejected | Verify the email address, password, and that the account has been verified. |
| A prediction is rejected | Confirm the region and soil type are supported and numeric inputs are within the observed dataset ranges. |
| API is unreachable | Confirm the backend process is running and inspect its terminal output. |

## 9. API explorer

For developers, open `http://127.0.0.1:8000/docs` to explore and try the API endpoints through FastAPI's interactive Swagger UI. See [API Documentation](API_DOCUMENTATION.md) for endpoint summaries and request examples.
