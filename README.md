# Base Network Arbitrage Monitor

This script monitors the price of WETH/USDC on the Base Mainnet across two different decentralized exchanges:
1. **Uniswap V3** (0.05% fee pool)
2. **BaseSwap** (Uniswap V2 fork)

## Setup

1. **Install dependencies**:
   ```bash
   pip install web3
   ```

2. **Run the script**:
   ```bash
   python arbitrage_monitor.py
   ```

## Configuration

- **RPC URL**: The script uses a public Base RPC. For better performance and rate limits, replace `RPC_URL` in `arbitrage_monitor.py` with your own (e.g., from Alchemy or Infura).
- **Threshold**: Currently set to 0.1%. You can adjust this in the `monitor()` function.
- **Tokens**: The script defaults to WETH and USDC on Base.

## How it works

- It fetches the `sqrtPriceX96` from Uniswap V3 and calculates the real-world price.
- It fetches the `reserves` from BaseSwap V2 and calculates the spot price.
- It compares the two prices and prints an alert if the difference exceeds the threshold.
