# Deployment Guide: Delivery Route Optimizer

This guide explains how to deploy your Streamlit application to **Streamlit Community Cloud** (the recommended way). Netlify is primarily for static websites, whereas Streamlit apps require a running Python server. Streamlit Cloud is free, easy, and integrated directly with GitHub.

## ⚠️ Important Limitations
*   **Database Persistence**: You are currently using **SQLite** (`delivery.db`). On cloud platforms (Streamlit Cloud, Heroku, Render), the filesystem is **ephemeral**. This means **any data you add (drivers, stops) will be lost when the app restarts or goes to sleep.**
    *   *Solution*: For a production app, use an external database like **Supabase**, **Neon (Postgres)**, or even **Google Sheets** for simple storage.
    *   *For now*: The app will work, but data won't persist across restarts.

## Step 1: Push to GitHub
We have already created a `.gitignore` file to ensure your API keys and virtual environment are NOT uploaded.

1.  **Initialize Git** (if not already done):
    ```bash
    git init
    git add .
    git commit -m "Initial commit of Delivery Optimizer"
    ```
2.  **Create a Repository on GitHub**:
    *   Go to GitHub -> New Repository.
    *   Name it (e.g., `delivery-optimizer`).
    *   Do **NOT** initialize with README/gitignore (you have them).
3.  **Push Code**:
    *   Copy the commands provided by GitHub, usually:
    ```bash
    git remote add origin https://github.com/YOUR_USERNAME/delivery-optimizer.git
    git branch -M main
    git push -u origin main
    ```

## Step 2: Deploy to Streamlit Cloud
1.  Go to [share.streamlit.io](https://share.streamlit.io/).
2.  Sign in with GitHub.
3.  Click **"New app"**.
4.  Select your repository (`delivery-optimizer`) and branch (`main`).
5.  **Main file path**: `app.py`.

## Step 3: Configure Secrets (Crucial!)
You must add your API Key securely so the app can use OpenRouteService without exposing the key in the code.

1.  In the deployment screen, click **"Advanced settings..."**.
2.  Or, if already deployed, go to your App Settings -> **Secrets**.
3.  Add the following TOML configuration:
    ```toml
    ORS_API_KEY = "your_actual_api_key_starts_with_5b3ce..."
    ```
    *(Copy the key from your local `.env` file)*
4.  Click **Save** and then **Deploy**.

## Alternative: Netlify (Not Recommended)
If you strictly require Netlify:
1.  Netlify does not natively support long-running Python processes like Streamlit.
2.  You would need to use a technology like **`stlite`** (running Streamlit in the browser via WebAssembly).
3.  **Why not?** `stlite` has limitations with networking (CORS issues) which might break the OpenRouteService integration, and it requires significant code changes to remove server-side database dependencies.

**Recommendation**: Stick to Streamlit Community Cloud for the best experience.
