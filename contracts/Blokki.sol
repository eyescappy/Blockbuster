// SPDX-License-Identifier: MIT
// BLOKKI — 2,222 voxel builders on Robinhood Chain (4663).
// Locked spec (2026-12-18):
// - Supply 2,222. Phases: Team 44 / GTD Free 1,444 / FCFS Free 444 / Public 290.
// - GTD: Merkle whitelist, free, max 1 per wallet.
// - FCFS: free, max 2 per wallet. Public: paid, max 5 per wallet, price set by owner.
// - Team: owner-only reserve mint, max 44 total.
// - Sequential token IDs. tokenURI = baseURI + tokenId + ".json"
// - Mint phases are opened by the OWNER wallet only (setPhase).
// - Proceeds stay in the contract until owner withdraw(). No treasury.
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC721/ERC721.sol";
import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/utils/cryptography/MerkleProof.sol";

contract Blokki is ERC721, Ownable {
    uint256 public constant MAX_SUPPLY = 2222;
    uint256 public constant TEAM_SUPPLY = 44;
    uint256 public constant GTD_SUPPLY = 1444;
    uint256 public constant FCFS_SUPPLY = 444;
    uint256 public constant PUBLIC_SUPPLY = 290;

    uint256 public constant GTD_MAX_PER_WALLET = 1;
    uint256 public constant FCFS_MAX_PER_WALLET = 2;
    uint256 public constant PUBLIC_MAX_PER_WALLET = 5;

    enum Phase { Closed, GTD, FCFS, Public }
    Phase public phase; // Closed on deploy

    uint256 public totalMinted;
    uint256 public teamMinted;
    uint256 public gtdMinted;
    uint256 public fcfsMinted;
    uint256 public publicMinted;
    uint256 public publicPrice; // wei, set by owner before Public phase
    bytes32 public gtdMerkleRoot;
    string private _baseTokenURI;

    mapping(address => uint256) public gtdClaimed;
    mapping(address => uint256) public fcfsClaimed;
    mapping(address => uint256) public publicClaimed;

    event PhaseChanged(Phase phase);
    event BaseURIChanged(string baseURI);
    event PublicPriceChanged(uint256 price);
    event GtdRootChanged(bytes32 root);

    constructor() ERC721("Blokki", "BLOKKI") Ownable(msg.sender) {
        phase = Phase.Closed;
        _baseTokenURI = "https://blokki.xyz/metadata/";
    }

    function _mintAmount(address to, uint256 amount) internal {
        for (uint256 i = 0; i < amount; i++) {
            totalMinted += 1;
            _safeMint(to, totalMinted);
        }
    }

    // TEAM: owner-only reserve, 44 total, any time before sellout.
    function mintTeam(uint256 amount) external onlyOwner {
        require(amount >= 1, "Amount >= 1");
        require(teamMinted + amount <= TEAM_SUPPLY, "Team supply exceeded");
        require(totalMinted + amount <= MAX_SUPPLY, "Exceeds supply");
        teamMinted += amount;
        _mintAmount(msg.sender, amount);
    }

    // GTD: Merkle whitelist, free, max 1 per wallet, 1,444 total.
    function mintGTD(bytes32[] calldata proof) external {
        require(phase == Phase.GTD, "GTD not open");
        require(gtdMinted < GTD_SUPPLY, "GTD sold out");
        require(gtdClaimed[msg.sender] < GTD_MAX_PER_WALLET, "GTD limit reached");
        bytes32 leaf = keccak256(abi.encodePacked(msg.sender));
        require(MerkleProof.verify(proof, gtdMerkleRoot, leaf), "Not on GTD list");
        gtdClaimed[msg.sender] += 1;
        gtdMinted += 1;
        _mintAmount(msg.sender, 1);
    }

    // FCFS: free, max 2 per wallet, 444 total.
    function mintFCFS(uint256 amount) external {
        require(phase == Phase.FCFS, "FCFS not open");
        require(amount >= 1, "Amount >= 1");
        require(fcfsMinted + amount <= FCFS_SUPPLY, "FCFS sold out");
        require(fcfsClaimed[msg.sender] + amount <= FCFS_MAX_PER_WALLET, "FCFS limit reached");
        fcfsClaimed[msg.sender] += amount;
        fcfsMinted += amount;
        _mintAmount(msg.sender, amount);
    }

    // PUBLIC: paid, max 5 per wallet, 290 total.
    function mintPublic(uint256 amount) external payable {
        require(phase == Phase.Public, "Public not open");
        require(amount >= 1, "Amount >= 1");
        require(publicMinted + amount <= PUBLIC_SUPPLY, "Public sold out");
        require(publicClaimed[msg.sender] + amount <= PUBLIC_MAX_PER_WALLET, "Public limit reached");
        require(msg.value == amount * publicPrice, "Wrong price");
        publicClaimed[msg.sender] += amount;
        publicMinted += amount;
        _mintAmount(msg.sender, amount);
    }

    // OWNER ONLY controls.
    function setPhase(Phase phase_) external onlyOwner {
        phase = phase_;
        emit PhaseChanged(phase_);
    }

    function setGtdMerkleRoot(bytes32 root) external onlyOwner {
        gtdMerkleRoot = root;
        emit GtdRootChanged(root);
    }

    function setPublicPrice(uint256 price) external onlyOwner {
        publicPrice = price;
        emit PublicPriceChanged(price);
    }

    function setBaseURI(string calldata baseURI_) external onlyOwner {
        _baseTokenURI = baseURI_;
        emit BaseURIChanged(baseURI_);
    }

    function _baseURI() internal view override returns (string memory) {
        return _baseTokenURI;
    }

    function tokenURI(uint256 tokenId) public view override returns (string memory) {
        require(_ownerOf(tokenId) != address(0), "Token does not exist");
        return string(abi.encodePacked(_baseURI(), _toString(tokenId), ".json"));
    }

    function _toString(uint256 value) internal pure returns (string memory) {
        if (value == 0) return "0";
        uint256 temp = value;
        uint256 digits;
        while (temp != 0) { digits++; temp /= 10; }
        bytes memory buffer = new bytes(digits);
        while (value != 0) {
            digits -= 1;
            buffer[digits] = bytes1(uint8(48 + uint256(value % 10)));
            value /= 10;
        }
        return string(buffer);
    }

    function withdraw() external onlyOwner {
        (bool ok, ) = payable(owner()).call{value: address(this).balance}("");
        require(ok, "Withdraw failed");
    }
}
