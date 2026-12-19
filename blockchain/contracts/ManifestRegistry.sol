// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ParticipantRegistry} from "./ParticipantRegistry.sol";
import {DocumentRegistry} from "./DocumentRegistry.sol";
import {CaseRegistry} from "./CaseRegistry.sol";
import {HandoffRegistry} from "./HandoffRegistry.sol";
import {ApprovalRegistry} from "./ApprovalRegistry.sol";

contract ManifestRegistry {
    bytes32 private constant DOMAIN = keccak256("FojasIA.Manifest.v1");

    struct Manifest {
        uint256 version;
        bytes32 handoffId;
        bytes32 referenceId;
        bytes32 digest;
    }

    DocumentRegistry public immutable documents;
    ApprovalRegistry public immutable approvals;
    mapping(bytes32 => Manifest) public manifests;

    error Unauthorized();
    error InvalidManifest();
    error EvidenceNotRegistered();

    event ManifestClosed(
        bytes32 indexed caseId, uint256 indexed version, bytes32 indexed handoffId, bytes32 referenceId, bytes32 digest
    );

    constructor(DocumentRegistry documents_, ApprovalRegistry approvals_) {
        documents = documents_;
        approvals = approvals_;
    }

    /// @notice These ABI-encoded bytes are the exact manifest v1 preimage.
    function manifestBytes(bytes32 handoffId, bytes32 referenceId) public view returns (bytes memory) {
        return encodeManifest(approvals.handoffs().getHandoff(handoffId), handoffId, referenceId);
    }

    function finalize(bytes32 caseId, uint256 version, bytes32 handoffId, bytes32 referenceId) external {
        HandoffRegistry.Handoff memory item = approvals.handoffs().getHandoff(handoffId);
        CaseRegistry cases = approvals.cases();
        if (
            version == 0 || item.caseId != caseId || item.version != version || referenceId == bytes32(0) ||
            referenceId == item.documentReference || cases.getCase(caseId).closedVersion != 0 ||
            !approvals.isApproved(handoffId)
        ) revert InvalidManifest();
        if (!cases.participants().hasRole(item.recipient, msg.sender, ParticipantRegistry.Role.Reviewer)) {
            revert Unauthorized();
        }

        bytes32 digest = sha256(encodeManifest(item, handoffId, referenceId));
        if (
            documents.getHash(item.documentReference, version) != item.documentDigest ||
            documents.getHash(referenceId, version) != digest
        ) revert EvidenceNotRegistered();

        cases.close(caseId, version);
        manifests[caseId] = Manifest(version, handoffId, referenceId, digest);
        emit ManifestClosed(caseId, version, handoffId, referenceId, digest);
    }

    function encodeManifest(HandoffRegistry.Handoff memory item, bytes32 handoffId, bytes32 referenceId)
        private view returns (bytes memory)
    {
        return abi.encode(
            DOMAIN, block.chainid, address(this), address(documents), item.caseId, item.version, handoffId,
            item.source, item.recipient, item.documentReference, item.documentDigest, referenceId
        );
    }
}
