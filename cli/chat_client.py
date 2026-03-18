"""Terminal-based chat client for LLM Twin pipeline."""

import asyncio
import sys
from typing import Optional
from uuid import UUID

try:
    import aiohttp
except ImportError:
    aiohttp = None

try:
    import websockets
except ImportError:
    websockets = None

from utils.logger import get_logger

log = get_logger(__name__)


class TerminalChatClient:
    """Interactive terminal chat client."""

    def __init__(self, server_url: str = "http://localhost:8000"):
        """Initialize terminal chat client.

        Args:
            server_url: Base server URL
        """
        self.server_url = server_url.rstrip("/")
        self.ws_url = self.server_url.replace("http", "ws")
        self.conversation_id: Optional[UUID] = None
        self.user_id = "cli-user"
        self.session: Optional[aiohttp.ClientSession] = None

    async def start(self):
        """Start the interactive chat session."""
        if not aiohttp:
            print("Error: aiohttp not installed. Install with: pip install aiohttp")
            return

        async with aiohttp.ClientSession() as session:
            self.session = session

            print("\n" + "="*60)
            print("🤖 LLM Twin Chat - Terminal Client")
            print("="*60)
            print("\nCommands:")
            print("  /new     - Create new conversation")
            print("  /list    - List conversations")
            print("  /help    - Show help")
            print("  /exit    - Exit chat")
            print("\nOr just type your message to start chatting!")
            print("="*60 + "\n")

            # Check if server is running
            if not await self.check_server():
                print("Error: Cannot connect to server. Is it running on {self.server_url}?")
                return

            # Main loop
            while True:
                try:
                    user_input = input("You: ").strip()

                    if not user_input:
                        continue

                    if user_input.startswith("/"):
                        await self.handle_command(user_input)
                    else:
                        if not self.conversation_id:
                            print("Creating new conversation...")
                            await self.create_conversation("Chat Session")

                        await self.send_message(user_input)

                except KeyboardInterrupt:
                    print("\n\nGoodbye! 👋")
                    break
                except Exception as e:
                    print(f"Error: {e}")

    async def check_server(self) -> bool:
        """Check if server is running."""
        try:
            async with self.session.get(f"{self.server_url}/health") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def handle_command(self, command: str):
        """Handle CLI commands."""
        parts = command.split()
        cmd = parts[0].lower()

        if cmd == "/new":
            title = " ".join(parts[1:]) or f"Chat Session {self.conversation_id}"
            await self.create_conversation(title)

        elif cmd == "/list":
            await self.list_conversations()

        elif cmd == "/help":
            self.show_help()

        elif cmd == "/exit":
            print("Goodbye! 👋")
            sys.exit(0)

        else:
            print(f"Unknown command: {cmd}. Type /help for available commands.")

    async def create_conversation(self, title: str):
        """Create a new conversation."""
        try:
            async with self.session.post(
                f"{self.server_url}/conversations",
                json={"user_id": self.user_id, "title": title},
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    self.conversation_id = UUID(data["id"])
                    print(f"\n✅ Created conversation: {title}\n")
                else:
                    print(f"Error creating conversation: {resp.status}")
        except Exception as e:
            print(f"Error: {e}")

    async def list_conversations(self):
        """List conversations."""
        try:
            async with self.session.get(
                f"{self.server_url}/conversations/{self.user_id}"
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    convs = data.get("conversations", [])

                    if not convs:
                        print("\nNo conversations yet.\n")
                        return

                    print("\nConversations:")
                    print("-" * 40)
                    for conv in convs:
                        marker = "→" if self.conversation_id == UUID(conv["id"]) else " "
                        print(f"{marker} {conv['title']}")
                        print(f"   Created: {conv['created_at'][:10]}")
                    print("-" * 40 + "\n")
                else:
                    print(f"Error fetching conversations: {resp.status}")
        except Exception as e:
            print(f"Error: {e}")

    async def send_message(self, message: str):
        """Send message and handle response."""
        if not self.conversation_id:
            print("Error: No conversation selected")
            return

        try:
            async with self.session.post(
                f"{self.server_url}/chat",
                json={
                    "conversation_id": str(self.conversation_id),
                    "message": message,
                },
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()

                    # Print response
                    print(f"\nAssistant: {data['response']}\n")

                    # If task was created, show task info
                    if data.get("task_id"):
                        print(f"📋 Task created: {data['task_id']}")
                        print(f"   Type: {data.get('task_type', 'unknown')}")
                        print(f"   Status: {data.get('status', 'unknown')}\n")

                        # Option to monitor task
                        monitor = input("Monitor task progress? (y/n): ").lower()
                        if monitor == "y":
                            await self.monitor_task(data["task_id"])
                else:
                    print(f"Error sending message: {resp.status}")
        except Exception as e:
            print(f"Error: {e}")

    async def monitor_task(self, task_id: str):
        """Monitor task progress via WebSocket."""
        if not websockets:
            print("Error: websockets not installed. Install with: pip install websockets")
            return

        try:
            ws_url = f"{self.ws_url}/ws/tasks/{task_id}"
            print(f"\nConnecting to task monitor...\n")

            async with websockets.connect(ws_url) as websocket:
                print("Connected. Monitoring progress (Ctrl+C to stop)...\n")

                try:
                    while True:
                        message = await asyncio.wait_for(websocket.recv(), timeout=60)
                        data = eval(message)  # Parse JSON
                        msg_data = data.get("data", {})

                        if msg_data.get("type") == "progress":
                            progress = msg_data.get("progress", 0)
                            bar_length = 30
                            filled = int(bar_length * progress / 100)
                            bar = "█" * filled + "░" * (bar_length - filled)
                            print(f"Progress: [{bar}] {progress:.1f}%", end="\r")

                        elif msg_data.get("type") == "status":
                            status = msg_data.get("status")
                            print(f"\nStatus: {status}")
                            if status in ["completed", "failed"]:
                                break

                        elif msg_data.get("type") == "log":
                            print(f"\n📝 {msg_data.get('log', '')}")

                        elif msg_data.get("type") == "error":
                            print(f"\n❌ Error: {msg_data.get('error', '')}")

                except asyncio.TimeoutError:
                    print("\nConnection timeout")
                except KeyboardInterrupt:
                    print("\n\nMonitoring stopped")

        except Exception as e:
            print(f"Error: {e}")

    def show_help(self):
        """Show help message."""
        print("""
Commands:
  /new [title]     - Create new conversation with optional title
  /list            - List all conversations
  /help            - Show this help message
  /exit            - Exit the chat

Examples:
  /new My LLM Project
  /list
  Fine-tune my model with 5000 documents
  What's the status of my task?
  Collect data from Medium and GitHub
        """)

    async def run(self):
        """Run the client."""
        await self.start()


async def main():
    """Main entry point."""
    client = TerminalChatClient()
    await client.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nGoodbye! 👋")
