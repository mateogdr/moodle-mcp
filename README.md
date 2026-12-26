# moodle-mcp: read-only Moodle access for AI assistants

An MCP server that lets Claude, or any other MCP client, read your own Moodle account: courses, deadlines, grades, announcements and files. It uses Moodle's official web services, so there is no browser and no scraping, and it cannot submit, edit or delete anything on Moodle.

It is a single Python file with one dependency, [`keyring`](https://github.com/jaraco/keyring), which keeps your key in the system credential store.

> Unofficial student project, not affiliated with Moodle or any university. Read [Before you use it](#before-you-use-it) first.

## Tools

| Tool | What it returns |
|---|---|
| `list_courses` | Courses you are enrolled in |
| `course_contents` | Sections, activities and files of a course |
| `assignments` | Assignments with instructions, opening, due and closing dates |
| `assignment_status` | Whether you submitted an assignment, its grade and feedback |
| `upcoming` | Pending deadlines and activities in the next days |
| `grades` | Your own grades in a course |
| `announcements` | Latest teacher announcements |
| `wikis` | Wiki pages of a course |
| `download_file` | Saves a Moodle file on your computer. The only tool that writes anything, and only locally |

## Before you use it

**1. Your university must allow it.** The server needs the web services used by the official Moodle mobile app, and only the site administrator can enable them. If the [Moodle app](https://download.moodle.org/mobile) works with your account, they are enabled. That does not mean your university approves of third-party tools, so check its terms of use.

**2. Follow the AI rules of each course.** This tool only reads, but what you do with the result is your responsibility. Some courses forbid AI in assignments.

**3. What you read is sent to your AI provider.** Grades, feedback, teaching material and names of teachers or classmates become part of the conversation. Check your provider's privacy settings, and do not republish material that is not yours.

## Get your key

Moodle calls it a *security key* or *token*. It is not your password, and this project never asks for your password.

1. Sign in to Moodle in your browser.
2. Open the user menu (top right) → **Preferences** → **Security keys**.
3. Copy the key of the service called **Moodle mobile web service**.

If the key is not displayed, **Reset** creates a new one. The previous key stops working, so the mobile app may ask you to sign in again.

If the page or the service is missing, sign in once with the official mobile app and look again. If it is still missing, your university does not offer it to students: ask its IT support. See also the [Moodle documentation](https://docs.moodle.org/en/Security_keys).

## Keep your key safe

**Treat the key like a password.** Anyone who has it can access Moodle as you. This server only reads, but the key itself may also allow submitting and editing through other programs.

- Type it only in `moodle-mcp setup`. Never paste it into a chat, an AI assistant, an issue, a screenshot or a file in a repository.
- Do not share it, not even with classmates. Each person uses their own.
- **If it leaks, reset it at once** in Preferences → Security keys. Deleting the message or the commit is not enough.

**On macOS**, the Keychain gives access to the Python program that saved the key, not only to moodle-mcp. Other scripts run with that same Python could read it without a prompt. Installing with `uv tool` or `pipx` may not prevent this, so only run code you trust. See the [keyring notes](https://github.com/jaraco/keyring#security-considerations).

What the server does to protect it:

| Risk | Protection |
|---|---|
| Key stored in a file | Saved in macOS Keychain, Windows Credential Manager or Linux Secret Service |
| Key leaked in a link or log | Sent in the body of HTTPS requests, never in a URL, and never included in results or errors |
| Key sent to another site | Stored together with its site address; redirects are not followed |
| Changes in your account | Only the 12 Moodle functions listed in `ALLOWED` can be called, and none submits or edits |
| Downloads outside their folder | File names are cleaned, and existing files are never overwritten |

Course content is written by other people and could contain text aimed at manipulating an AI assistant. The server removes text hidden with common HTML tricks, leaving `[hidden text removed]` in its place, and tells the client to treat the rest as data. That is not a guarantee, because text can be disguised in other ways: review what your assistant proposes, especially if it also has access to your email or files. Downloaded files are not scanned, so open them with the same care as any other download.

## How to run

Requirements: Python 3.10 or later and [uv](https://docs.astral.sh/uv/) (or `pipx`, with the same arguments).

1. Install it:
   ```bash
   uv tool install git+https://github.com/mateogdr/moodle-mcp
   ```

2. Save your site address and key. The key is not shown while you paste it, and it is only saved if it works:
   ```bash
   moodle-mcp setup
   ```
   The address is the part before `/my/` or `/course/`. Some universities use a subfolder, such as `https://moodle.example.edu/campus`.

3. Add it to your client. In Claude Code:
   ```bash
   claude mcp add --scope user moodle -- moodle-mcp
   ```
   In Claude Desktop and other clients, add this to the MCP configuration file:
   ```json
   {
     "mcpServers": {
       "moodle": { "command": "moodle-mcp" }
     }
   }
   ```
   If the client cannot find the command, use its full path (`which moodle-mcp`, or `where moodle-mcp` on Windows).

Then ask something like *"What do I have to hand in this week?"*

| Command | Description |
|---|---|
| `moodle-mcp setup` | Save or replace the site address and key |
| `moodle-mcp check` | Test the connection and list functions your site does not offer |
| `moodle-mcp logout` | Remove the key from this computer |

Files are saved in `~/Downloads/moodle-mcp`. Set `MOODLE_DOWNLOAD_DIR` to change it.

On machines without a credential store, such as a server, you can set `MOODLE_URL` and `MOODLE_TOKEN` as environment variables. This is less safe: do not write them in a configuration file that you share or commit.

## Compatibility

Designed for any Moodle site with mobile web services enabled. So far it has been tested with a real account on one: Universidad Politécnica de Madrid. If you try it on another, please open an issue with the result, without including your key or personal data.

## Known limitations

- One Moodle account at a time.
- Universities with single sign-on may not show a key to students.
- `announcements` only reads the announcements forum, not the other forums.
- Some sites disable part of the functions; `moodle-mcp check` tells you which.
- Quizzes and private messages are not included.

## Report a security problem

Use [private reporting](https://github.com/mateogdr/moodle-mcp/security/advisories/new) instead of a public issue. Never include your key.

## Tests

They use invented data, so no account or key is needed:

```bash
python -m unittest discover -s tests
```

## License

[MIT](LICENSE)

---

**Author:** Mateo Garrido, Data Systems Engineering student at ETSIT-UPM
