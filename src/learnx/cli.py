# src/learnx/cli.py - ULTIMATE RETRO GAMING EDITION

import asyncio
from typing import Optional
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.layout import Layout
from rich.align import Align
from rich import box
from rich.style import Style
import httpx
import time
from datetime import datetime

console = Console()

# Retro color theme
RETRO_GREEN = "#00ff00"
RETRO_CYAN = "#00ffff"
RETRO_YELLOW = "#ffff00"
RETRO_MAGENTA = "#ff00ff"
RETRO_RED = "#ff0000"


class LearnXCLI:
    """Retro-styled terminal learning interface."""
    
    def __init__(self):
        self.api_url = "http://localhost:8000"
        self.token: Optional[str] = None
        self.user_id: Optional[int] = None
        self.username: Optional[str] = None
        self.xp = 0
        self.level = 1
        
    def show_banner(self):
        """Display epic retro ASCII banner with animation."""
        banner = f"""
[{RETRO_CYAN}]╔═══════════════════════════════════════════════════════════════╗
║                                                               ║
║   [bold {RETRO_GREEN}]██╗     ███████╗ █████╗ ██████╗ ███╗   ██╗██╗  ██╗[/]        ║
║   [bold {RETRO_GREEN}]██║     ██╔════╝██╔══██╗██╔══██╗████╗  ██║╚██╗██╔╝[/]        ║
║   [bold {RETRO_GREEN}]██║     █████╗  ███████║██████╔╝██╔██╗ ██║ ╚███╔╝[/]         ║
║   [bold {RETRO_GREEN}]██║     ██╔══╝  ██╔══██║██╔══██╗██║╚██╗██║ ██╔██╗[/]         ║
║   [bold {RETRO_GREEN}]███████╗███████╗██║  ██║██║  ██║██║ ╚████║██╔╝ ██╗[/]        ║
║   [bold {RETRO_GREEN}]╚══════╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝  ╚═╝[/]        ║
║                                                               ║
║          [bold {RETRO_YELLOW}]🚀 AI-POWERED PERSONALIZED LEARNING 🧠[/]               ║
║                 [dim]Learn Anything, Anytime[/]                      ║
╚═══════════════════════════════════════════════════════════════╝[/]
"""
        console.print(banner)
        
        # Animated loading
        with Progress(
            SpinnerColumn(spinner_name="dots"),
            TextColumn(f"[{RETRO_CYAN}]INITIALIZING NEURAL NETWORK..."),
            console=console,
            transient=True
        ) as progress:
            progress.add_task("", total=None)
            time.sleep(1)
        
        console.print(f"[{RETRO_GREEN}]✓ SYSTEM READY[/]\n")
    
    async def login(self):
        """Epic login sequence."""
        console.print(Panel(
            f"[bold {RETRO_CYAN}]🔐 AUTHENTICATION PROTOCOL[/]\n[dim]Enter your credentials[/]",
            border_style=RETRO_CYAN,
            box=box.DOUBLE
        ))
        
        username = console.input(f"[{RETRO_YELLOW}]➤ USERNAME:[/] ")
        password = console.input(f"[{RETRO_YELLOW}]➤ PASSWORD:[/] ", password=True)
        
        with Progress(
            SpinnerColumn(spinner_name="bouncingBar"),
            TextColumn(f"[{RETRO_CYAN}]VERIFYING CREDENTIALS..."),
            console=console
        ) as progress:
            progress.add_task("", total=None)
            
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{self.api_url}/auth/login",
                        json={"username": username, "password": password},
                        timeout=10.0
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        self.token = data["token"]
                        self.user_id = data["user_id"]
                        self.username = username
                        
                        await asyncio.sleep(0.5)
                        console.print(f"\n[bold {RETRO_GREEN}]✓ ACCESS GRANTED[/]")
                        console.print(f"[{RETRO_CYAN}]Welcome back, {username}![/]\n")
                        return True
                    else:
                        await asyncio.sleep(0.5)
                        console.print(f"\n[bold {RETRO_RED}]✗ ACCESS DENIED[/]")
                        console.print(f"[{RETRO_RED}]Invalid credentials[/]\n")
                        return False
            except Exception as e:
                console.print(f"\n[bold {RETRO_RED}]✗ CONNECTION ERROR[/]")
                console.print(f"[dim]{str(e)}[/]\n")
                return False
    
    async def register(self):
        """Registration with retro style."""
        console.print(Panel(
            f"[bold {RETRO_GREEN}]📝 NEW USER REGISTRATION[/]\n[dim]Create your learning profile[/]",
            border_style=RETRO_GREEN,
            box=box.DOUBLE
        ))
        
        username = console.input(f"[{RETRO_YELLOW}]➤ USERNAME:[/] ")
        password = console.input(f"[{RETRO_YELLOW}]➤ PASSWORD:[/] ", password=True)
        email = console.input(f"[{RETRO_YELLOW}]➤ EMAIL (optional):[/] ") or None
        topic = console.input(f"[{RETRO_YELLOW}]➤ LEARNING TOPIC:[/] ")
        
        try:
            days = int(console.input(f"[{RETRO_YELLOW}]➤ DURATION (days):[/] "))
            minutes = int(console.input(f"[{RETRO_YELLOW}]➤ DAILY TIME (minutes):[/] "))
        except ValueError:
            console.print(f"[{RETRO_YELLOW}]⚠ Using defaults: 30 days, 60 minutes[/]")
            days = 30
            minutes = 60
        
        with Progress(
            SpinnerColumn(spinner_name="arc"),
            TextColumn(f"[{RETRO_GREEN}]CREATING PROFILE..."),
            BarColumn(bar_width=40),
            console=console
        ) as progress:
            task = progress.add_task("", total=100)
            
            try:
                async with httpx.AsyncClient() as client:
                    for i in range(0, 100, 20):
                        progress.update(task, completed=i)
                        await asyncio.sleep(0.1)
                    
                    response = await client.post(
                        f"{self.api_url}/auth/register",
                        json={
                            "username": username,
                            "password": password,
                            "email": email,
                            "topic": topic,
                            "days": days,
                            "minutes_per_day": minutes
                        },
                        timeout=10.0
                    )
                    
                    progress.update(task, completed=100)
                    
                    if response.status_code == 201:
                        data = response.json()
                        self.token = data["token"]
                        self.user_id = data["user_id"]
                        self.username = username
                        
                        await asyncio.sleep(0.3)
                        console.print(f"\n[bold {RETRO_GREEN}]✓ REGISTRATION SUCCESSFUL[/]")
                        console.print(f"[{RETRO_CYAN}]Welcome to LearnX, {username}![/]\n")
                        return True
                    else:
                        error = response.json().get('error', {})
                        console.print(f"\n[bold {RETRO_RED}]✗ REGISTRATION FAILED[/]")
                        console.print(f"[{RETRO_RED}]{error.get('message', 'Unknown error')}[/]\n")
                        return False
            except Exception as e:
                console.print(f"\n[bold {RETRO_RED}]✗ ERROR[/]")
                console.print(f"[dim]{str(e)}[/]\n")
                return False
    
    async def show_dashboard(self):
        """Epic retro dashboard with glowing effects."""
        headers = {"Authorization": f"Bearer {self.token}"}
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                plan_response = await client.get(
                    f"{self.api_url}/plan/{self.user_id}",
                    headers=headers
                )
                
                if plan_response.status_code == 404:
                    console.print(f"\n[{RETRO_YELLOW}]⚠ NO LEARNING PLAN DETECTED[/]")
                    console.print(f"[{RETRO_CYAN}]Initializing AI planner...[/]\n")
                    await self.create_plan()
                    
                    # Retry
                    plan_response = await client.get(
                        f"{self.api_url}/plan/{self.user_id}",
                        headers=headers
                    )
                    
                    if plan_response.status_code != 200:
                        console.print(f"[{RETRO_RED}]✗ Failed to load plan[/]\n")
                        return
                
                if plan_response.status_code != 200:
                    console.print(f"[{RETRO_RED}]✗ Error {plan_response.status_code}[/]\n")
                    return
                
                plan_data = plan_response.json()
                
                if not plan_data.get("ok"):
                    console.print(f"[{RETRO_RED}]✗ Invalid response[/]\n")
                    return
                
                plan = plan_data.get("plan")
                if not plan:
                    console.print(f"[{RETRO_RED}]✗ No plan data[/]\n")
                    return
                
                # Create epic layout
                layout = Layout()
                layout.split_column(
                    Layout(name="header", size=7),
                    Layout(name="body"),
                    Layout(name="footer", size=5)
                )
                
                # Glowing header
                current_time = datetime.now().strftime("%H:%M:%S")
                header_content = Text()
                header_content.append("╔" + "═" * 58 + "╗\n", style=RETRO_CYAN)
                header_content.append(f"║ PLAYER: ", style=RETRO_CYAN)
                header_content.append(f"{self.username:20s}", style=f"bold {RETRO_GREEN}")
                header_content.append(f" │ LVL: ", style=RETRO_CYAN)
                header_content.append(f"{self.level:02d}", style=f"bold {RETRO_YELLOW}")
                header_content.append(f" │ XP: ", style=RETRO_CYAN)
                header_content.append(f"{self.xp:05d}", style=f"bold {RETRO_MAGENTA}")
                header_content.append(" ║\n", style=RETRO_CYAN)
                header_content.append("╠" + "═" * 58 + "╣\n", style=RETRO_CYAN)
                header_content.append(f"║ QUEST: ", style=RETRO_CYAN)
                header_content.append(f"{plan['topic']:30s}", style=f"bold {RETRO_YELLOW}")
                header_content.append(f" ({plan['total_days']} days)", style=RETRO_CYAN)
                header_content.append(" ║\n", style=RETRO_CYAN)
                header_content.append("║ TIME: ", style=RETRO_CYAN)
                header_content.append(f"{current_time}", style=f"bold {RETRO_GREEN}")
                header_content.append(f" │ DAILY: {plan.get('daily_minutes', 0)}min", style=RETRO_CYAN)
                header_content.append(" " * 20 + "║\n", style=RETRO_CYAN)
                header_content.append("╚" + "═" * 58 + "╝", style=RETRO_CYAN)
                
                layout["header"].update(Align.center(header_content))
                
                # Epic quest table
                table = Table(
                    title=f"[bold {RETRO_MAGENTA}]⚔ YOUR LEARNING QUESTS ⚔[/]",
                    box=box.DOUBLE_EDGE,
                    border_style=RETRO_CYAN,
                    header_style=f"bold {RETRO_YELLOW}",
                    show_lines=True
                )
                
                table.add_column("DAY", style=RETRO_CYAN, width=6, justify="center")
                table.add_column("QUEST NAME", style=RETRO_GREEN, width=42)
                table.add_column("STATUS", style=RETRO_YELLOW, width=12, justify="center")
                
                nodes = plan.get("nodes", [])
                for idx, node in enumerate(nodes[:10], 1):
                    state = node.get("state", "unknown")
                    
                    # Epic status indicators
                    status_map = {
                        "pending_generation": f"[{RETRO_YELLOW}]⏳ LOCKED[/]",
                        "generating": f"[{RETRO_CYAN}]⚙ LOADING[/]",
                        "published": f"[{RETRO_GREEN}]✓ READY[/]",
                        "validated": f"[{RETRO_GREEN}]★ VERIFIED[/]",
                        "failed": f"[{RETRO_RED}]✗ ERROR[/]"
                    }
                    status = status_map.get(state, f"[dim]{state}[/]")
                    
                    title = node.get("title", "Untitled Quest")
                    day_num = node.get("scheduled_day", idx)
                    
                    # Add row with style
                    row_style = None
                    if day_num == 1:
                        row_style = f"bold {RETRO_GREEN}"
                    
                    table.add_row(
                        f"#{day_num:02d}",
                        title[:40] + "..." if len(title) > 40 else title,
                        status,
                        style=row_style
                    )
                
                layout["body"].update(table)
                
                # Epic footer with controls
                footer_content = Text()
                footer_content.append("\n╔" + "═" * 58 + "╗\n", style=RETRO_CYAN)
                footer_content.append("║ ", style=RETRO_CYAN)
                footer_content.append("[S]", style=f"bold {RETRO_GREEN}")
                footer_content.append(" Start Quest  ", style="dim")
                footer_content.append("[P]", style=f"bold {RETRO_YELLOW}")
                footer_content.append(" Progress  ", style="dim")
                footer_content.append("[R]", style=f"bold {RETRO_MAGENTA}")
                footer_content.append(" Regenerate  ", style="dim")
                footer_content.append("[Q]", style=f"bold {RETRO_RED}")
                footer_content.append(" Quit", style="dim")
                footer_content.append("  ║\n", style=RETRO_CYAN)
                footer_content.append("╚" + "═" * 58 + "╝", style=RETRO_CYAN)
                
                layout["footer"].update(Align.center(footer_content))
                
                console.print(layout)
                
        except httpx.TimeoutException:
            console.print(f"\n[{RETRO_RED}]✗ CONNECTION TIMEOUT[/]\n")
        except Exception as e:
            console.print(f"\n[{RETRO_RED}]✗ ERROR: {str(e)}[/]\n")
    
    async def create_plan(self):
        """AI plan generation with epic visuals."""
        headers = {"Authorization": f"Bearer {self.token}"}
        
        console.print(Panel(
            f"[bold {RETRO_CYAN}]🤖 AI NEURAL NETWORK ACTIVATED[/]\n"
            f"[dim]Analyzing your learning profile...[/]",
            border_style=RETRO_CYAN,
            box=box.DOUBLE
        ))
        
        with Progress(
            SpinnerColumn(spinner_name="dots12"),
            TextColumn("[progress.description]"),
            BarColumn(bar_width=40),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console
        ) as progress:
            task = progress.add_task(
                f"[{RETRO_CYAN}]Generating personalized curriculum...",
                total=100
            )
            
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    # Simulate AI thinking
                    for i in range(0, 70, 10):
                        progress.update(task, completed=i)
                        await asyncio.sleep(0.2)
                    
                    response = await client.post(
                        f"{self.api_url}/agent/planner/invoke",
                        json={"user_id": self.user_id, "force": False},
                        headers=headers
                    )
                    
                    for i in range(70, 100, 10):
                        progress.update(task, completed=i)
                        await asyncio.sleep(0.1)
                    
                    if response.status_code == 200:
                        data = response.json()
                        lesson_count = len(data.get('plan', []))
                        progress.update(task, completed=100)
                        await asyncio.sleep(0.3)
                        
                        console.print(f"\n[bold {RETRO_GREEN}]✓ PLAN GENERATED[/]")
                        console.print(f"[{RETRO_CYAN}]Created {lesson_count} quests for your journey![/]\n")
                    else:
                        console.print(f"\n[{RETRO_RED}]✗ Generation failed[/]\n")
                        
            except Exception as e:
                console.print(f"\n[{RETRO_RED}]✗ ERROR: {str(e)}[/]\n")
    
    async def main_menu(self):
        """Main menu with retro aesthetic."""
        while True:
            console.print(f"\n[bold {RETRO_CYAN}]╔{'═' * 30}╗[/]")
            console.print(f"[bold {RETRO_CYAN}]║[/] [bold {RETRO_YELLOW}]    COMMAND CENTER    [/] [bold {RETRO_CYAN}]    ║[/]")
            console.print(f"[bold {RETRO_CYAN}]╠{'═' * 30}╣[/]")
            console.print(f"[bold {RETRO_CYAN}]║[/] [{RETRO_GREEN}]1[/] ⚔ View Dashboard     [{RETRO_CYAN}]║[/]")
            console.print(f"[bold {RETRO_CYAN}]║[/] [{RETRO_GREEN}]2[/] 📚 Start Quest        [{RETRO_CYAN}]║[/]")
            console.print(f"[bold {RETRO_CYAN}]║[/] [{RETRO_GREEN}]3[/] 📊 Progress Stats     [{RETRO_CYAN}]║[/]")
            console.print(f"[bold {RETRO_CYAN}]║[/] [{RETRO_GREEN}]4[/] 🔄 Regenerate Plan    [{RETRO_CYAN}]║[/]")
            console.print(f"[bold {RETRO_CYAN}]║[/] [{RETRO_RED}]5[/] 🚪 Logout             [{RETRO_CYAN}]║[/]")
            console.print(f"[bold {RETRO_CYAN}]╚{'═' * 30}╝[/]\n")
            
            choice = console.input(f"[{RETRO_YELLOW}]➤ SELECT:[/] ")
            
            if choice == "1":
                await self.show_dashboard()
            elif choice == "2":
                console.print(f"[{RETRO_YELLOW}]⚠ Quest system coming soon...[/]\n")
            elif choice == "3":
                console.print(f"[{RETRO_YELLOW}]⚠ Stats system coming soon...[/]\n")
            elif choice == "4":
                await self.create_plan()
                await self.show_dashboard()
            elif choice == "5":
                self.token = None
                self.user_id = None
                console.print(f"\n[{RETRO_GREEN}]✓ LOGGED OUT[/]")
                console.print(f"[{RETRO_CYAN}]See you next time, warrior![/]\n")
                break
            else:
                console.print(f"[{RETRO_RED}]✗ Invalid command[/]\n")
            
            await asyncio.sleep(0.3)
    
    async def run(self):
        """Main application loop."""
        self.show_banner()
        
        while True:
            if not self.token:
                console.print(f"\n[bold {RETRO_CYAN}]╔{'═' * 30}╗[/]")
                console.print(f"[bold {RETRO_CYAN}]║[/] [bold {RETRO_YELLOW}]      MAIN MENU      [/] [bold {RETRO_CYAN}]    ║[/]")
                console.print(f"[bold {RETRO_CYAN}]╠{'═' * 30}╣[/]")
                console.print(f"[bold {RETRO_CYAN}]║[/] [{RETRO_GREEN}]1[/] 🔐 Login               [{RETRO_CYAN}]║[/]")
                console.print(f"[bold {RETRO_CYAN}]║[/] [{RETRO_GREEN}]2[/] 📝 Register            [{RETRO_CYAN}]║[/]")
                console.print(f"[bold {RETRO_CYAN}]║[/] [{RETRO_RED}]3[/] 🚪 Exit                [{RETRO_CYAN}]║[/]")
                console.print(f"[bold {RETRO_CYAN}]╚{'═' * 30}╝[/]\n")
                
                choice = console.input(f"[{RETRO_YELLOW}]➤ SELECT:[/] ")
                
                if choice == "1":
                    if await self.login():
                        await self.main_menu()
                elif choice == "2":
                    if await self.register():
                        await self.main_menu()
                elif choice == "3":
                    console.print(f"\n[{RETRO_GREEN}]✓ SYSTEM SHUTDOWN[/]")
                    console.print(f"[{RETRO_CYAN}]Thank you for using LearnX![/]\n")
                    break
                else:
                    console.print(f"[{RETRO_RED}]✗ Invalid command[/]\n")
            else:
                await self.main_menu()


def main():
    """CLI entry point."""
    cli = LearnXCLI()
    try:
        asyncio.run(cli.run())
    except KeyboardInterrupt:
        console.print(f"\n\n[{RETRO_YELLOW}]⚠ INTERRUPTED BY USER[/]\n")
    except Exception as e:
        console.print(f"\n[bold {RETRO_RED}]✗ FATAL ERROR: {str(e)}[/]\n")


if __name__ == "__main__":
    main()