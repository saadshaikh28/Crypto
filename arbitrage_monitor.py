import time
import math
from web3 import Web3

# Base Mainnet RPC
# Using a public RPC - you can replace this with your Alchemy/Infura ID for better performance
RPC_URL = "https://base-mainnet.g.alchemy.com/v2/CKTISTK_H8SnCDXioyE6C"
w3 = Web3(Web3.HTTPProvider(RPC_URL))

# Token Addresses on Base
WETH = Web3.to_checksum_address("0x4200000000000000000000000000000000000006")
USDC = Web3.to_checksum_address("0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913")

# DEX Pool Addresses for WETH/USDC on Base
# Uniswap V3 WETH/USDC (0.05% fee pool)
UNI_V3_POOL = Web3.to_checksum_address("0xd0b53d9277642d899df5c87a3966a349a798f224")
# BaseSwap WETH/USDC (Uniswap V2 fork)
BASESWAP_V2_POOL = Web3.to_checksum_address("0x88A43bbDF9D098eEC7bCEda4e2494615dfD9bB9C")

# Minimal ABIs
V2_PAIR_ABI = [
    {
        "constant": True,
        "inputs": [],
        "name": "getReserves",
        "outputs": [
            {"name": "reserve0", "type": "uint112"},
            {"name": "reserve1", "type": "uint112"},
            {"name": "blockTimestampLast", "type": "uint32"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {"constant": True, "inputs": [], "name": "token0", "outputs": [{"name": "", "type": "address"}], "stateMutability": "view", "type": "function"},
]

V3_POOL_ABI = [
    {
        "constant": True,
        "inputs": [],
        "name": "slot0",
        "outputs": [
            {"internalType": "uint160", "name": "sqrtPriceX96", "type": "uint160"},
            {"internalType": "int24", "name": "tick", "type": "int24"},
            {"internalType": "uint16", "name": "observationIndex", "type": "uint16"},
            {"internalType": "uint16", "name": "observationCardinality", "type": "uint16"},
            {"internalType": "uint16", "name": "observationCardinalityNext", "type": "uint16"},
            {"internalType": "uint8", "name": "feeProtocol", "type": "uint8"},
            {"internalType": "bool", "name": "unlocked", "type": "bool"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {"constant": True, "inputs": [], "name": "token0", "outputs": [{"name": "", "type": "address"}], "stateMutability": "view", "type": "function"},
]

def get_v2_price(pool_address):
    contract = w3.eth.contract(address=pool_address, abi=V2_PAIR_ABI)
    reserves = contract.functions.getReserves().call()
    token0 = contract.functions.token0().call().lower()
    
    # USDC (6 decimals), WETH (18 decimals)
    if token0 == USDC.lower():
        # token0 is USDC, token1 is WETH
        # Price of WETH in terms of USDC = reserves[0] / reserves[1] (with decimal adjustment)
        price = (reserves[0] / 10**6) / (reserves[1] / 10**18)
    else:
        # token0 is WETH, token1 is USDC
        # Price of WETH in terms of USDC = reserves[1] / reserves[0] (with decimal adjustment)
        price = (reserves[1] / 10**6) / (reserves[0] / 10**18)
    return price

def get_v3_price(pool_address):
    contract = w3.eth.contract(address=pool_address, abi=V3_POOL_ABI)
    slot0 = contract.functions.slot0().call()
    sqrtPriceX96 = slot0[0]
    token0 = contract.functions.token0().call().lower()
    
    # price = (sqrtPriceX96 / 2^96)^2
    price_raw = (sqrtPriceX96 / (2**96)) ** 2
    
    # Decimal adjustment
    # price = (amount1 / 10^dec1) / (amount0 / 10^dec0)
    # price = (amount1 / amount0) * 10^(dec0 - dec1)
    
    if token0 == WETH.lower():
        # WETH is token0 (18), USDC is token1 (6)
        # Price = price_raw * 10^(18 - 6) = price_raw * 10^12
        price = price_raw * (10**12)
    else:
        # USDC is token0 (6), WETH is token1 (18)
        # Price of token1 in terms of token0 = price_raw
        # We want price of WETH in terms of USDC
        # price_raw = USDC_amount / WETH_amount (after decimal adj)
        # Price = 1 / (price_raw * 10^(6 - 18)) = 1 / (price_raw * 10^-12)
        price = 1 / (price_raw * (10**-12))
        
    return price

def monitor():
    print("--- Base Network Price Arbitrage Monitor ---")
    print(f"Connecting to RPC: {RPC_URL}")
    
    if not w3.is_connected():
        print("Error: Could not connect to Base Network. Check your RPC URL.")
        return

    print("Successfully connected to Base Mainnet.")
    print(f"Monitoring WETH/USDC pair:")
    print(f"- Uniswap V3 (0.05%): {UNI_V3_POOL}")
    print(f"- BaseSwap V2: {BASESWAP_V2_POOL}")
    print("-" * 50)

    while True:
        try:
            p_v3 = get_v3_price(UNI_V3_POOL)
            p_v2 = get_v2_price(BASESWAP_V2_POOL)
            
            diff = abs(p_v3 - p_v2)
            percent_diff = (diff / min(p_v3, p_v2)) * 100
            
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            print(f"[{timestamp}] UniV3: ${p_v3:,.2f} | BaseSwapV2: ${p_v2:,.2f} | Diff: ${diff:,.2f} ({percent_diff:.4f}%)")
            
            # Print specifically if a significant difference is found
            if percent_diff > 0.1: # Threshold: 0.1%
                print(f" >> [ALERT] Significant price difference found: {percent_diff:.4f}%")
                if p_v3 > p_v2:
                    print(f" >> Buy on BaseSwap [${p_v2:,.2f}] -> Sell on Uniswap V3 [${p_v3:,.2f}]")
                else:
                    print(f" >> Buy on Uniswap V3 [${p_v3:,.2f}] -> Sell on BaseSwap [${p_v2:,.2f}]")
            
            time.sleep(5) # Poll every 5 seconds
            
        except KeyboardInterrupt:
            print("\nMonitoring stopped by user.")
            break
        except Exception as e:
            print(f"Error occurred: {e}")
            time.sleep(10)

if __name__ == "__main__":
    monitor()
