# Frontend-to-LLM Integration Checklist

## Feature checklist

- [x] App shell and route layout exists
- [x] Auth state and session persistence exist
- [x] Chat state and message persistence exist
- [x] Chat composer supports text input and attachments
- [x] Voice input and voice-note features exist
- [x] User navigation and admin views exist
- [x] Viewer workflow and model storage are present
- [x] Frontend chat state now calls the live LLM proxy route instead of a mocked response
- [x] Backend health is verified from the Python service
- [x] Frontend error handling for rejected or unavailable LLM requests exists
- [ ] Successful model response is rendered in chat with a loaded model
- [ ] Attachment prompt contexts are retained during a live request with a loaded model

## Live verification status

- Backend endpoint: http://127.0.0.1:8000
- Frontend API proxy: /api/chat
- Verified health response: HTTP 200 with {"status":"healthy","service":"local-llm-api"}
- Verified live model-call state: HTTP 400 with {"detail":"No active model. Load and start a model first."}

## Remaining blocker

The frontend and backend are now connected at the transport layer, but the real LLM route is still blocked because no model has been loaded in the Python service. The app is ready for live integration once the model is started or downloaded using the LLM server controls.

## Notes

This list reflects runtime verification instead of mock assumptions, and it will stay green only after a real model response is returned successfully.
