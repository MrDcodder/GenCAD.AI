<div align="center">
<img width="1200" height="475" alt="GHBanner" src="https://ai.google.dev/static/site-assets/images/share-ais-513315318.png" />
</div>

# Run and deploy your AI Studio app

This contains everything you need to run your app locally.

View your app in AI Studio: https://ai.studio/apps/48d18adc-584e-40f5-b7c7-01cd4fd06d1c

## Run Locally

**Prerequisites:**  Node.js


1. Install dependencies:
   `pnpm install`
2. Verify `.env.local` contains `QWEN_URL=http://127.0.0.1:8080`.
3. The app starts the local CUDA llama.cpp server with Qwen when needed.
4. Run the app:
   `pnpm run dev`
