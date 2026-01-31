import asyncio
import os
import logging
from datetime import datetime
from dotenv import load_dotenv
from solana.rpc.async_api import AsyncClient
from solana.rpc.websocket_api import connect
from solders.pubkey import Pubkey
from solders.signature import Signature
from solana.rpc.types import TxOpts

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("solana_listener.log"),
        logging.StreamHandler()
    ]
)

opportunity_logger = logging.getLogger("opportunity")
opp_handler = logging.FileHandler("opportunities.log")
opp_handler.setFormatter(logging.Formatter('%(asctime)s - %(message)s'))
opportunity_logger.addHandler(opp_handler)
opportunity_logger.setLevel(logging.INFO)

load_dotenv()

# Configuration
# Note: Use a reliable RPC. Public mainnet-beta might rate limit get_transaction calls.
WS_URL = os.getenv("SOLANA_WS_URL", "wss://api.mainnet-beta.solana.com")
HTTP_URL = WS_URL.replace("wss://", "https://").replace("ws://", "http://")
RAYDIUM_PROGRAM_ID = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"
ORCA_PROGRAM_ID = "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc"
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"

# Cache for latest prices
# { TokenMint: { "Raydium": (price, timestamp), "Orca": (price, timestamp) } }
price_cache = {}

async def get_swap_details(client, signature):
    """
    Fetches transaction details and parses token balance changes to find the swap price.
    """
    try:
        # Fetch transaction with max supported transaction version
        response = await client.get_transaction(
            Signature.from_string(signature),
            encoding="json",
            max_supported_transaction_version=0,
            commitment="confirmed"
        )
        
        if not response.value:
            return None
        
        meta = response.value.transaction.meta
        if not meta:
            return None

        # Compare pre and post token balances
        pre_balances = {b.mint: b for b in meta.pre_token_balances}
        post_balances = {b.mint: b for b in meta.post_token_balances}
        
        mints = set(pre_balances.keys()) | set(post_balances.keys())
        
        usdc_change = 0
        token_mint = None
        token_change = 0
        
        for mint in mints:
            pre = pre_balances.get(str(mint))
            post = post_balances.get(str(mint))
            
            pre_amt = float(pre.ui_token_amount.ui_amount) if pre and pre.ui_token_amount.ui_amount else 0
            post_amt = float(post.ui_token_amount.ui_amount) if post and post.ui_token_amount.ui_amount else 0
            
            diff = post_amt - pre_amt
            
            if str(mint) == USDC_MINT:
                usdc_change = abs(diff)
            elif diff != 0:
                token_mint = str(mint)
                token_change = abs(diff)
        
        if usdc_change > 0 and token_change > 0:
            price = usdc_change / token_change
            return token_mint, price
            
    except Exception as e:
        # logging.debug(f"Error fetching TX {signature}: {e}")
        pass
    return None

async def process_notification(client, notification, dex_name):
    logs = notification.value.logs
    signature = str(notification.value.signature)
    
    # Check if it's a swap instruction
    is_swap = False
    if dex_name == "Raydium":
        if any("ray_log" in log or "Swap" in log for log in logs):
            is_swap = True
    elif dex_name == "Orca":
        if any("Whirlpool: Swap" in log for log in logs):
            is_swap = True
            
    if not is_swap:
        return

    # Fetch details
    details = await get_swap_details(client, signature)
    if details:
        mint, price = details
        if mint not in price_cache:
            price_cache[mint] = {"Raydium": None, "Orca": None}
            
        price_cache[mint][dex_name] = (price, datetime.now())
        logging.info(f"[{dex_name}] {mint[:8]}... Price: ${price:.6f}")
        
        # Check for arbitrage opportunity
        other_dex = "Orca" if dex_name == "Raydium" else "Raydium"
        other_data = price_cache[mint][other_dex]
        
        if other_data:
            other_price, other_ts = other_data
            # Check if other price is recent (e.g., last 60 seconds)
            if (datetime.now() - other_ts).total_seconds() < 60:
                diff = abs(price - other_price)
                percent_diff = (diff / min(price, other_price)) * 100
                
                if percent_diff > 1.0:
                    msg = f"OPPORTUNITY FOUND: {mint} | {dex_name}: ${price:.6f} vs {other_dex}: ${other_price:.6f} | Diff: {percent_diff:.2f}%"
                    opportunity_logger.info(msg)
                    logging.info("!!! " + msg + " !!!")

async def monitor_solana():
    logging.info(f"Connecting to Solana WebSocket: {WS_URL}")
    logging.info(f"Connecting to Solana HTTP: {HTTP_URL}")
    
    async with connect(WS_URL) as ws:
        async with AsyncClient(HTTP_URL) as client:
            # Subscribe to Raydium logs
            await ws.logs_subscribe(
                filter={"mentions": [RAYDIUM_PROGRAM_ID]},
                commitment="confirmed"
            )
            logging.info(f"Subscribed to Raydium logs")
            
            # Subscribe to Orca logs
            await ws.logs_subscribe(
                filter={"mentions": [ORCA_PROGRAM_ID]},
                commitment="confirmed"
            )
            logging.info(f"Subscribed to Orca logs")
            
            while True:
                try:
                    # Receive next message
                    responses = await ws.recv()
                    # Response can be a list if multiple notifications arrive
                    for response in responses:
                        # Determine which program it belongs to
                        logs = response.value.logs
                        dex_name = None
                        if any(RAYDIUM_PROGRAM_ID in log or "Raydium" in log for log in logs):
                            dex_name = "Raydium"
                        elif any(ORCA_PROGRAM_ID in log or "Whirlpool" in log for log in logs):
                            dex_name = "Orca"
                        
                        if dex_name:
                            asyncio.create_task(process_notification(client, response, dex_name))
                            
                except Exception as e:
                    logging.error(f"Error in loop: {e}")
                    await asyncio.sleep(1)

if __name__ == "__main__":
    try:
        asyncio.run(monitor_solana())
    except KeyboardInterrupt:
        logging.info("Stopped by user.")
