// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ParticipantRegistry} from "./ParticipantRegistry.sol";

contract HandoffRegistry {
    struct Handoff {
        bytes32 caseId;
        uint256 version;
        bytes32 source;
        bytes32 recipient;
        bytes32 documentReference;
        bytes32 documentDigest;
        address deliveredBy;
        address acknowledgedBy;
    }

    ParticipantRegistry public immutable participants;
    mapping(bytes32 => Handoff) private handoffs;

    error Unauthorized();
    error InvalidHandoff();
    error HandoffConflict();

    event Delivered(bytes32 indexed handoffId, bytes32 indexed caseId, uint256 indexed version, address actor);
    event Acknowledged(bytes32 indexed handoffId, address indexed actor);

    constructor(ParticipantRegistry participants_) {
        participants = participants_;
    }

    function deliver(
        bytes32 handoffId, bytes32 caseId, uint256 version, bytes32 source, bytes32 recipient,
        bytes32 documentReference, bytes32 documentDigest
    ) external returns (bool) {
        if (!participants.hasRole(source, msg.sender, ParticipantRegistry.Role.Source)) revert Unauthorized();
        if (
            handoffId == bytes32(0) || caseId == bytes32(0) || version == 0 || source == recipient ||
            !participants.organizations(recipient) || documentReference == bytes32(0) || documentDigest == bytes32(0)
        ) revert InvalidHandoff();

        Handoff storage previous = handoffs[handoffId];
        if (previous.deliveredBy != address(0)) {
            if (
                previous.caseId != caseId || previous.version != version || previous.source != source ||
                previous.recipient != recipient || previous.documentReference != documentReference ||
                previous.documentDigest != documentDigest || previous.deliveredBy != msg.sender
            ) revert HandoffConflict();
            return false;
        }
        handoffs[handoffId] = Handoff(
            caseId, version, source, recipient, documentReference, documentDigest, msg.sender, address(0)
        );
        emit Delivered(handoffId, caseId, version, msg.sender);
        return true;
    }

    function acknowledge(bytes32 handoffId) external returns (bool) {
        Handoff storage item = handoffs[handoffId];
        if (item.deliveredBy == address(0)) revert InvalidHandoff();
        if (
            msg.sender == item.deliveredBy ||
            !participants.hasRole(item.recipient, msg.sender, ParticipantRegistry.Role.Receiver)
        ) revert Unauthorized();
        if (item.acknowledgedBy == msg.sender) return false;
        if (item.acknowledgedBy != address(0)) revert HandoffConflict();
        item.acknowledgedBy = msg.sender;
        emit Acknowledged(handoffId, msg.sender);
        return true;
    }

    function getHandoff(bytes32 handoffId) external view returns (Handoff memory) {
        return handoffs[handoffId];
    }
}
