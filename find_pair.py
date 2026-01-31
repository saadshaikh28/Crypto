from web3 import Web3

RPC_URL = "https://base-mainnet.g.alchemy.com/v2/CKTISTK_H8SnCDXioyE6C"
w3 = Web3(Web3.HTTPProvider(RPC_URL))

V2_FACTORY_ABI = [
    {"constant": True, "inputs": [{"name": "tokenA", "type": "address"}, {"name": "tokenB", "type": "address"}], "name": "getPair", "outputs": [{"name": "pair", "type": "address"}], "stateMutability": "view", "type": "function"}
]

V3_FACTORY_ABI = [
    {"inputs": [{"internalType": "address", "name": "tokenA", "type": "address"}, {"internalType": "address", "name": "tokenB", "type": "address"}, {"internalType": "uint24", "name": "fee", "type": "uint24"}], "name": "getPool", "outputs": [{"internalType": "address", "name": "pool", "type": "address"}], "stateMutability": "view", "type": "function"}
]

WETH = Web3.to_checksum_address("0x4200000000000000000000000000000000000006")
USDC = Web3.to_checksum_address("0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913")

# Corrected Factories
BASESWAP_FACTORY = Web3.to_checksum_address("0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6")
UNISWAP_V3_FACTORY = Web3.to_checksum_address("0x33128a8fC17869897dcE68Ed026d694621f6FDfD")

def find_pool():
    # V2
    v2_factory = w3.eth.contract(address=BASESWAP_FACTORY, abi=V2_FACTORY_ABI)
    v2_pair = v2_factory.functions.getPair(WETH, USDC).call()
    print(f"BaseSwap V2 Pair: {v2_pair}")
    
    # V3 (0.05% fee = 500)
    v3_factory = w3.eth.contract(address=UNISWAP_V3_FACTORY, abi=V3_FACTORY_ABI)
    v3_pool = v3_factory.functions.getPool(WETH, USDC, 500).call()
    print(f"Uniswap V3 Pool (500): {v3_pool}")

if __name__ == "__main__":
    find_pool()
