// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ParticipantRegistry} from "./ParticipantRegistry.sol";

contract CaseRegistry {
    struct Case {
        bytes32 requester;
        bytes32 source;
        bytes32 recipient;
        address openedBy;
        uint256 closedVersion;
    }

    ParticipantRegistry public immutable participants;
    address public finalizer;
    mapping(bytes32 => Case) private cases;

    error Unauthorized();
    error InvalidCase();
    error InvalidFinalizer();

    event FinalizerSet(address indexed finalizer);
    event CaseOpened(bytes32 indexed caseId, address indexed actor, bytes32 requester, bytes32 source, bytes32 recipient);
    event CaseClosed(bytes32 indexed caseId, uint256 indexed version);

    constructor(ParticipantRegistry participants_) {
        participants = participants_;
    }

    function setFinalizer(address finalizer_) external {
        if (msg.sender != participants.admin()) revert Unauthorized();
        if (finalizer != address(0) || finalizer_.code.length == 0) revert InvalidFinalizer();
        finalizer = finalizer_;
        emit FinalizerSet(finalizer_);
    }

    function open(bytes32 caseId, bytes32 requester, bytes32 source, bytes32 recipient) external {
        if (!participants.hasRole(requester, msg.sender, ParticipantRegistry.Role.Requester)) revert Unauthorized();
        if (
            caseId == bytes32(0) || cases[caseId].openedBy != address(0) || source == recipient ||
            !participants.organizations(source) || !participants.organizations(recipient)
        ) revert InvalidCase();
        cases[caseId] = Case(requester, source, recipient, msg.sender, 0);
        emit CaseOpened(caseId, msg.sender, requester, source, recipient);
    }

    function close(bytes32 caseId, uint256 version) external {
        if (msg.sender != finalizer) revert Unauthorized();
        Case storage item = cases[caseId];
        if (item.openedBy == address(0) || item.closedVersion != 0 || version == 0) revert InvalidCase();
        item.closedVersion = version;
        emit CaseClosed(caseId, version);
    }

    function getCase(bytes32 caseId) external view returns (Case memory) {
        return cases[caseId];
    }
}
