// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC1155/ERC1155.sol";
import "@openzeppelin/contracts/access/Ownable.sol";

contract TrinityWitnessEditions is ERC1155, Ownable {
    struct WitnessEdition {
        bytes32 merkleRoot;
        string receiptCid;
        string arcLabel;
        uint64 timestampUnix;
        bool exists;
    }

    // Domain anchor: aiagency101.xyo ERC-721 tokenId
    uint256 public constant DOMAIN_ERC721_TOKEN_ID =
        23265368770215002797535824755483335265611191279016202908190967489528951110311;

    mapping(uint256 => WitnessEdition) public editions;

    event WitnessEditionMinted(
        uint256 indexed tokenId,
        address indexed recipient,
        uint256 amount,
        bytes32 merkleRoot,
        string receiptCid,
        string arcLabel
    );

    constructor(string memory baseUri) ERC1155(baseUri) Ownable(msg.sender) {}

    function mintWitnessEdition(
        address recipient,
        uint256 tokenId,
        uint256 amount,
        bytes32 merkleRoot,
        string calldata receiptCid,
        string calldata arcLabel,
        uint64 timestampUnix
    ) external onlyOwner {
        require(!editions[tokenId].exists, "Edition already sealed");
        require(amount > 0, "Amount must be > 0");

        editions[tokenId] = WitnessEdition({
            merkleRoot: merkleRoot,
            receiptCid: receiptCid,
            arcLabel: arcLabel,
            timestampUnix: timestampUnix,
            exists: true
        });

        _mint(recipient, tokenId, amount, "");

        emit WitnessEditionMinted(
            tokenId,
            recipient,
            amount,
            merkleRoot,
            receiptCid,
            arcLabel
        );
    }

    function verifyOrderedInclusion(
        uint256 tokenId,
        bytes32 leaf,
        bytes32[] calldata siblings,
        bool[] calldata isRightSibling
    ) external view returns (bool) {
        require(editions[tokenId].exists, "Unknown tokenId");
        require(siblings.length == isRightSibling.length, "Length mismatch");

        bytes32 cur = leaf;
        for (uint256 i = 0; i < siblings.length; i++) {
            if (isRightSibling[i]) {
                cur = keccak256(abi.encodePacked(cur, siblings[i]));
            } else {
                cur = keccak256(abi.encodePacked(siblings[i], cur));
            }
        }
        return cur == editions[tokenId].merkleRoot;
    }
}
