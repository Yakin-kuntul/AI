"use client";

import { useState, useEffect } from "react";

// Replace these with your actual contract details
const CONTRACT_ADDRESS = "0x0000000000000000000000000000000000000000";
const CHAIN_ID = "0x1"; // Ethereum Mainnet (use "0x5" for Goerli testnet)
const CHAIN_NAME = "Ethereum Mainnet";
const OPENSEA_URL = "https://opensea.io/collection/your-collection-name";

// Simple ERC721 Free Mint ABI
const MINT_ABI = [
  {
    inputs: [],
    name: "freeMint",
    outputs: [],
    stateMutability: "nonpayable",
    type: "function",
  },
  {
    inputs: [],
    name: "totalSupply",
    outputs: [{ internalType: "uint256", name: "", type: "uint256" }],
    stateMutability: "view",
    type: "function",
  },
  {
    inputs: [],
    name: "maxSupply",
    outputs: [{ internalType: "uint256", name: "", type: "uint256" }],
    stateMutability: "view",
    type: "function",
  },
];

export default function Home() {
  const [account, setAccount] = useState<string | null>(null);
  const [isMinting, setIsMinting] = useState(false);
  const [mintSuccess, setMintSuccess] = useState(false);
  const [txHash, setTxHash] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [totalMinted, setTotalMinted] = useState<number>(0);
  const [maxSupply] = useState<number>(10000);

  useEffect(() => {
    checkWalletConnection();
  }, []);

  async function checkWalletConnection() {
    if (typeof window !== "undefined" && (window as any).ethereum) {
      try {
        const accounts = await (window as any).ethereum.request({
          method: "eth_accounts",
        });
        if (accounts.length > 0) {
          setAccount(accounts[0]);
        }
      } catch (err) {
        console.error("Error checking wallet:", err);
      }
    }
  }

  async function connectWallet() {
    setError(null);
    if (typeof window === "undefined" || !(window as any).ethereum) {
      setError("Please install MetaMask to mint NFTs!");
      return;
    }

    try {
      // Request account access
      const accounts = await (window as any).ethereum.request({
        method: "eth_requestAccounts",
      });
      setAccount(accounts[0]);

      // Switch to correct network
      try {
        await (window as any).ethereum.request({
          method: "wallet_switchEthereumChain",
          params: [{ chainId: CHAIN_ID }],
        });
      } catch (switchError: any) {
        if (switchError.code === 4902) {
          setError(`Please add ${CHAIN_NAME} to your wallet.`);
        }
      }
    } catch (err: any) {
      if (err.code === 4001) {
        setError("Connection rejected. Please try again.");
      } else {
        setError("Failed to connect wallet.");
      }
    }
  }

  async function disconnectWallet() {
    setAccount(null);
    setMintSuccess(false);
    setTxHash(null);
    setError(null);
  }

  async function mint() {
    if (!account) {
      setError("Please connect your wallet first.");
      return;
    }

    setIsMinting(true);
    setError(null);
    setMintSuccess(false);

    try {
      // Encode the freeMint function call
      const functionSignature = "0x" + "5b70ea9f"; // keccak256("freeMint()") first 4 bytes

      const txHash = await (window as any).ethereum.request({
        method: "eth_sendTransaction",
        params: [
          {
            from: account,
            to: CONTRACT_ADDRESS,
            data: functionSignature,
            value: "0x0", // Free mint - no ETH required
          },
        ],
      });

      setTxHash(txHash);
      setMintSuccess(true);
      setTotalMinted((prev) => prev + 1);
    } catch (err: any) {
      if (err.code === 4001) {
        setError("Transaction rejected by user.");
      } else if (err.message?.includes("insufficient funds")) {
        setError("Insufficient funds for gas fees.");
      } else {
        setError("Mint failed. Please try again.");
      }
      console.error("Mint error:", err);
    } finally {
      setIsMinting(false);
    }
  }

  function shortenAddress(address: string) {
    return `${address.slice(0, 6)}...${address.slice(-4)}`;
  }

  return (
    <main className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-4 border-b border-white/10">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-full bg-gradient-to-r from-purple-500 to-pink-500"></div>
          <span className="font-bold text-lg">FreeMint NFT</span>
        </div>
        <div className="flex items-center gap-4">
          <a
            href={OPENSEA_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-gray-400 hover:text-white transition-colors"
          >
            OpenSea
          </a>
          {account ? (
            <button
              onClick={disconnectWallet}
              className="px-4 py-2 bg-white/10 border border-white/20 rounded-lg text-sm hover:bg-white/20 transition-all"
            >
              {shortenAddress(account)}
            </button>
          ) : (
            <button
              onClick={connectWallet}
              className="px-4 py-2 bg-gradient-to-r from-purple-600 to-pink-600 rounded-lg text-sm font-medium hover:from-purple-500 hover:to-pink-500 transition-all"
            >
              Connect Wallet
            </button>
          )}
        </div>
      </header>

      {/* Main Content */}
      <div className="flex-1 flex items-center justify-center px-6 py-12">
        <div className="max-w-4xl w-full grid md:grid-cols-2 gap-12 items-center">
          {/* NFT Preview */}
          <div className="flex justify-center">
            <div className="relative">
              <div className="w-72 h-72 md:w-80 md:h-80 rounded-2xl bg-gradient-to-br from-purple-600 via-pink-500 to-orange-400 gradient-animate glow-animation float-animation flex items-center justify-center">
                <div className="text-center">
                  <div className="text-6xl mb-2">&#x1F48E;</div>
                  <p className="text-white font-bold text-xl">FREE MINT</p>
                  <p className="text-white/70 text-sm">Exclusive NFT</p>
                </div>
              </div>
              {/* Decorative elements */}
              <div className="absolute -top-4 -right-4 w-8 h-8 rounded-full bg-purple-500/30 blur-sm"></div>
              <div className="absolute -bottom-6 -left-6 w-12 h-12 rounded-full bg-pink-500/20 blur-md"></div>
            </div>
          </div>

          {/* Mint Info */}
          <div className="space-y-6">
            <div>
              <h1 className="text-4xl md:text-5xl font-bold mb-3">
                Free Mint{" "}
                <span className="bg-gradient-to-r from-purple-400 to-pink-400 bg-clip-text text-transparent">
                  NFT
                </span>
              </h1>
              <p className="text-gray-400 text-lg">
                Claim your exclusive NFT for free. Only gas fees required.
                View your collection on OpenSea after minting.
              </p>
            </div>

            {/* Stats */}
            <div className="grid grid-cols-3 gap-4">
              <div className="bg-white/5 border border-white/10 rounded-xl p-4 text-center">
                <p className="text-2xl font-bold">{totalMinted}</p>
                <p className="text-xs text-gray-400">Minted</p>
              </div>
              <div className="bg-white/5 border border-white/10 rounded-xl p-4 text-center">
                <p className="text-2xl font-bold">{maxSupply.toLocaleString()}</p>
                <p className="text-xs text-gray-400">Max Supply</p>
              </div>
              <div className="bg-white/5 border border-white/10 rounded-xl p-4 text-center">
                <p className="text-2xl font-bold text-green-400">FREE</p>
                <p className="text-xs text-gray-400">Price</p>
              </div>
            </div>

            {/* Progress bar */}
            <div className="space-y-2">
              <div className="flex justify-between text-sm text-gray-400">
                <span>Progress</span>
                <span>{totalMinted} / {maxSupply.toLocaleString()}</span>
              </div>
              <div className="w-full bg-white/10 rounded-full h-3">
                <div
                  className="bg-gradient-to-r from-purple-500 to-pink-500 h-3 rounded-full transition-all duration-500"
                  style={{ width: `${(totalMinted / maxSupply) * 100}%` }}
                ></div>
              </div>
            </div>

            {/* Mint Button */}
            {!account ? (
              <button
                onClick={connectWallet}
                className="w-full py-4 bg-gradient-to-r from-purple-600 to-pink-600 rounded-xl font-bold text-lg hover:from-purple-500 hover:to-pink-500 transition-all transform hover:scale-[1.02] active:scale-[0.98]"
              >
                Connect Wallet to Mint
              </button>
            ) : (
              <button
                onClick={mint}
                disabled={isMinting}
                className="w-full py-4 bg-gradient-to-r from-purple-600 to-pink-600 rounded-xl font-bold text-lg hover:from-purple-500 hover:to-pink-500 transition-all transform hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none"
              >
                {isMinting ? (
                  <span className="flex items-center justify-center gap-2">
                    <svg
                      className="animate-spin h-5 w-5"
                      viewBox="0 0 24 24"
                    >
                      <circle
                        className="opacity-25"
                        cx="12"
                        cy="12"
                        r="10"
                        stroke="currentColor"
                        strokeWidth="4"
                        fill="none"
                      ></circle>
                      <path
                        className="opacity-75"
                        fill="currentColor"
                        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                      ></path>
                    </svg>
                    Minting...
                  </span>
                ) : (
                  "Mint Now (Free)"
                )}
              </button>
            )}

            {/* Success Message */}
            {mintSuccess && (
              <div className="bg-green-500/10 border border-green-500/30 rounded-xl p-4 space-y-2">
                <p className="text-green-400 font-medium flex items-center gap-2">
                  <span>&#x2705;</span> Mint Successful!
                </p>
                {txHash && (
                  <a
                    href={`https://etherscan.io/tx/${txHash}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-sm text-blue-400 hover:underline block"
                  >
                    View Transaction on Etherscan
                  </a>
                )}
                <a
                  href={OPENSEA_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 mt-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 rounded-lg text-sm font-medium transition-colors"
                >
                  <svg className="w-4 h-4" viewBox="0 0 90 90" fill="currentColor">
                    <path d="M45 0C20.151 0 0 20.151 0 45C0 69.849 20.151 90 45 90C69.849 90 90 69.849 90 45C90 20.151 69.858 0 45 0ZM22.203 46.512L22.392 46.206L34.101 27.891C34.272 27.63 34.677 27.657 34.803 27.945C36.756 32.328 38.448 37.782 37.656 41.175C37.323 42.57 36.396 44.46 35.352 46.206C35.217 46.458 35.073 46.71 34.911 46.953C34.839 47.061 34.713 47.124 34.578 47.124H22.545C22.242 47.124 22.062 46.791 22.203 46.512ZM74.376 52.812C74.376 52.983 74.277 53.127 74.133 53.19C73.224 53.577 70.119 55.008 68.832 56.799C65.538 61.38 63.027 67.932 57.402 67.932H33.948C25.632 67.932 18.9 61.173 18.9 52.83V52.56C18.9 52.344 19.08 52.164 19.305 52.164H32.373C32.634 52.164 32.823 52.398 32.805 52.659C32.706 53.505 32.868 54.378 33.273 55.17C34.047 56.745 35.658 57.726 37.395 57.726H43.866V52.677H37.467C37.161 52.677 36.981 52.32 37.161 52.065C37.224 51.975 37.296 51.876 37.368 51.768C37.971 50.871 38.835 49.5 39.699 47.925C40.311 46.818 40.905 45.63 41.382 44.442C41.472 44.235 41.544 44.01 41.616 43.803C41.742 43.398 41.868 43.02 41.958 42.642C42.048 42.318 42.12 41.976 42.192 41.652C42.408 40.59 42.498 39.474 42.498 38.313C42.498 37.863 42.48 37.395 42.444 36.945C42.426 36.459 42.372 35.973 42.318 35.487C42.282 35.073 42.21 34.668 42.138 34.254C42.048 33.66 41.922 33.075 41.796 32.49L41.76 32.328C41.67 31.968 41.598 31.626 41.49 31.266C41.172 30.186 40.818 29.133 40.428 28.152C40.293 27.756 40.131 27.378 39.969 27C39.738 26.46 39.501 25.974 39.282 25.506C39.168 25.29 39.069 25.092 38.961 24.885C38.844 24.66 38.718 24.435 38.601 24.219C38.52 24.066 38.421 23.922 38.358 23.778L37.8 22.8C37.71 22.635 37.863 22.44 38.043 22.494L42.228 23.616H42.237C42.246 23.616 42.246 23.616 42.255 23.616L42.795 23.769L43.389 23.94L43.596 24.003V20.574C43.596 19.152 44.739 18 46.152 18C46.863 18 47.502 18.288 47.961 18.756C48.42 19.224 48.708 19.863 48.708 20.574V25.506L49.143 25.623C49.179 25.632 49.215 25.65 49.251 25.677C49.377 25.767 49.557 25.902 49.797 26.064C49.983 26.199 50.187 26.37 50.436 26.541C50.922 26.892 51.498 27.333 52.11 27.846C52.29 27.99 52.461 28.143 52.623 28.296C53.415 29.007 54.315 29.862 55.143 30.843C55.368 31.113 55.584 31.392 55.8 31.68C56.016 31.977 56.25 32.265 56.439 32.562C56.7 32.958 56.988 33.372 57.222 33.804C57.33 34.002 57.456 34.209 57.555 34.416C57.852 34.983 58.095 35.568 58.311 36.153C58.392 36.378 58.464 36.621 58.518 36.855C58.689 37.467 58.806 38.097 58.86 38.727C58.878 38.916 58.887 39.114 58.896 39.303C58.914 39.738 58.896 40.173 58.842 40.617C58.806 40.878 58.752 41.13 58.689 41.391C58.626 41.643 58.554 41.904 58.464 42.156C58.293 42.669 58.086 43.164 57.843 43.632C57.762 43.812 57.663 44.001 57.564 44.181C57.447 44.379 57.33 44.559 57.222 44.73C57.069 44.964 56.907 45.207 56.736 45.423C56.592 45.639 56.439 45.855 56.268 46.044C56.034 46.332 55.809 46.602 55.566 46.872C55.404 47.061 55.224 47.259 55.044 47.43C54.864 47.628 54.675 47.808 54.504 47.97C54.225 48.24 53.991 48.456 53.793 48.627L53.361 49.005C53.271 49.086 53.154 49.131 53.028 49.131H48.708V52.677H53.577C54.648 52.677 55.665 52.299 56.484 51.606C56.745 51.381 57.924 50.355 59.337 49.05C59.382 49.005 59.445 48.969 59.517 48.951L74.007 44.784C74.25 44.712 74.376 44.946 74.376 45.189V52.812Z" />
                  </svg>
                  View on OpenSea
                </a>
              </div>
            )}

            {/* Error Message */}
            {error && (
              <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4">
                <p className="text-red-400 text-sm flex items-center gap-2">
                  <span>&#x26A0;&#xFE0F;</span> {error}
                </p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Footer */}
      <footer className="border-t border-white/10 px-6 py-6">
        <div className="max-w-4xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <p className="text-gray-500 text-sm">
            &copy; 2024 FreeMint NFT. All rights reserved.
          </p>
          <div className="flex items-center gap-6">
            <a
              href={OPENSEA_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="text-gray-400 hover:text-white transition-colors text-sm"
            >
              OpenSea
            </a>
            <a
              href={`https://etherscan.io/address/${CONTRACT_ADDRESS}`}
              target="_blank"
              rel="noopener noreferrer"
              className="text-gray-400 hover:text-white transition-colors text-sm"
            >
              Contract
            </a>
          </div>
        </div>
      </footer>
    </main>
  );
}
