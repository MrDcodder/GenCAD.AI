# Chat UI - Standalone Version

This is a standalone HTML/CSS/JavaScript implementation of a chat interface, located in a separate folder inside the V1.0 directory as requested.

## Features

- **Left Sidebar**: Collapsible sidebar with all panels:
  - Search
  - New Chat
  - Imagine
  - Automations
  - Skills
  - Projects
  - History
  - User (with sign-in and settings)

- **Main Chat Area**:
  - Poem welcome message
  - Interactive chat messages with user/AI distinction
  - Timestamp display
  - Avatar indicators

- **Input Bar**:
  - File attachment button
  - Text input with auto-resizing
  - Send button
  - Model switching dropdown

- **Interactive Elements**:
  - Sidebar toggle (collapse/expand)
  - Message sending with simulated AI responses
  - Enter key to send (Shift+Enter for new line)
  - Auto-resizing textarea

- **Theme**: Dark/Light theme toggle

- **Navigation**: Button in the header to navigate to the Assembly Viewer page

## File Structure

```
chat-standalone/
├── index.html          # Main HTML file with embedded JavaScript
├── style.css           # Additional styling
├── logo.png            # Application logo
└── README.md           # This file
```

## Usage

Simply open `index.html` in any modern web browser to use the chat interface.

The chat is fully interactive:
- Type messages and press Enter to send
- Click the sidebar toggle to collapse/expand the sidebar
- Use the search, user, and model menus
- Toggle between dark and light themes
- Click the "Assembly Viewer" button in the header to navigate to the 3D viewer
- Messages simulate AI responses for demonstration

## Customization

To modify the chat behavior, edit the JavaScript in `index.html`:
- Modify the `messages` array to change initial messages
- Adjust the AI response logic in the `sendMessage()` function
- Change the poem or welcome message in the HTML
- Update the logo by replacing `logo.png`

## Notes

This standalone version is located outside the Next.js application structure as requested, while still providing a fully functional and interactive chat UI that matches the layout and features shown in the reference image.