# HatsuneMiku

**A Windows AI desktop assistant powered by Google Gemini.**

HatsuneMiku is a desktop AI assistant built with Python and PySide6. It provides text-based AI conversations and real-time voice interaction through the Gemini API.

## Features

- AI text conversations powered by Google Gemini
- Real-time voice conversations using Gemini Live
- Desktop interface built with PySide6
- User accounts and local conversation storage
- Secure API key storage using Windows Credential Manager
- Microphone input and voice responses
- Optional desktop and computer interaction features

## Requirements

- Windows 10 or Windows 11 (64-bit)
- Internet connection
- A Google Gemini API key
- Python 3.11 or 3.12 for running from source

## Installation

### Option 1: Windows Installer

1. Download the latest `HatsuneMiku_Setup.exe` from the GitHub Releases page.
2. Run the installer.
3. Launch HatsuneMiku.
4. Create your account.
5. Open Settings and enter your own Gemini API key.

### Option 2: Run from Source

1. Install Python 3.12.
2. Clone or download this repository.
3. Open the project folder in PowerShell.
4. Run:

```powershell
.\setup.bat
```

5. Start the application:

```powershell
.\run.bat
```

## Gemini API Key

Each user must provide their own API key.

1. Create an API key through [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Open HatsuneMiku.
3. Navigate to Settings.
4. Enter and save your API key.

The application stores the key using Windows Credential Manager through Python Keyring. API keys should never be committed to GitHub or shared with other users.

## Building

To build the Windows application:

1. Install the project dependencies.
2. Run:

```powershell
.\build_HatsuneMiku_fixed.bat
```

3. Compile `HatsuneMiku_Setup.iss` using Inno Setup to generate the installer.

## Privacy and Security

- Each user supplies their own Gemini API key.
- API keys are stored locally using Windows Credential Manager.
- Conversations and application data are stored locally.
- Text and audio sent to Gemini are processed by Google's services.
- Do not send sensitive personal information through AI services.

## Important Notes

- Gemini features require an internet connection.
- API usage is subject to Google's pricing, quotas, and rate limits.
- Availability of Gemini Live models may change.
- Never publish API keys, personal databases, credentials, or private user data.

## License

A license has not yet been specified. All rights and permissions should be clarified before redistribution.

---

## العربية

HatsuneMiku هو مساعد ذكاء اصطناعي يعمل على Windows، يوفر المحادثة النصية والصوتية المباشرة باستخدام Google Gemini.

يحتاج كل مستخدم إلى مفتاح Gemini API الخاص به، ويتم حفظ المفتاح محليا باستخدام Windows Credential Manager.

المشروع مفتوح المصدر للنشر والمساهمة بعد تحديد الترخيص المناسب.