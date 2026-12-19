// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ParticipantRegistry} from "./ParticipantRegistry.sol";
import {CaseRegistry} from "./CaseRegistry.sol";
import {HandoffRegistry} from "./HandoffRegistry.sol";

/// @notice One reviewer decision per acknowledged handoff, scoped to its immutable version.
contract ApprovalRegistry {
    struct Decision {
        address reviewer;
        bool approved;
        uint64 expiresAt;
    }

    CaseRegistry public immutable cases;
    HandoffRegistry public immutable handoffs;
    mapping(bytes32 => Decision) public decisions;

    error Unauthorized();
    error InvalidDecision();
    error RegistryMismatch();

    event Decided(bytes32 indexed handoffId, address indexed reviewer, bool approved, uint64 expiresAt);

    constructor(CaseRegistry cases_, HandoffRegistry handoffs_) {
        if (cases_.participants() != handoffs_.participants()) revert RegistryMismatch();
        cases = cases_;
        handoffs = handoffs_;
    }

    function decide(bytes32 handoffId, bool approved, uint64 expiresAt) external {
        HandoffRegistry.Handoff memory item = handoffs.getHandoff(handoffId);
        CaseRegistry.Case memory expedition = cases.getCase(item.caseId);
        if (
            item.acknowledgedBy == address(0) || expedition.openedBy == address(0) || expedition.closedVersion != 0 ||
            expedition.source != item.source || expedition.recipient != item.recipient ||
            decisions[handoffId].reviewer != address(0) || expiresAt <= block.timestamp
        ) revert InvalidDecision();
        if (
            msg.sender == expedition.openedBy || msg.sender == item.deliveredBy || msg.sender == item.acknowledgedBy ||
            !cases.participants().hasRole(item.recipient, msg.sender, ParticipantRegistry.Role.Reviewer)
        ) revert Unauthorized();
        decisions[handoffId] = Decision(msg.sender, approved, expiresAt);
        emit Decided(handoffId, msg.sender, approved, expiresAt);
    }

    function isApproved(bytes32 handoffId) external view returns (bool) {
        Decision storage decision = decisions[handoffId];
        return decision.approved && block.timestamp < decision.expiresAt &&
            cases.participants().hasRole(
                handoffs.getHandoff(handoffId).recipient, decision.reviewer, ParticipantRegistry.Role.Reviewer
            );
    }
}
