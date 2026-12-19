// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @notice Roles for synthetic participants, scoped to a test organization.
contract ParticipantRegistry {
    enum Role { Requester, Source, Receiver, Reviewer, Verifier }

    address public immutable admin;
    mapping(bytes32 => bool) public organizations;
    mapping(bytes32 => mapping(address => mapping(Role => bool))) public hasRole;

    error Unauthorized();
    error InvalidParticipant();

    event OrganizationAdded(bytes32 indexed organization);
    event RoleChanged(bytes32 indexed organization, address indexed account, Role indexed role, bool enabled);

    constructor(address admin_) {
        if (admin_ == address(0)) revert InvalidParticipant();
        admin = admin_;
    }

    function addOrganization(bytes32 organization) external {
        if (msg.sender != admin) revert Unauthorized();
        if (organization == bytes32(0) || organizations[organization]) revert InvalidParticipant();
        organizations[organization] = true;
        emit OrganizationAdded(organization);
    }

    function setRole(bytes32 organization, address account, Role role, bool enabled) external {
        if (msg.sender != admin) revert Unauthorized();
        if (!organizations[organization] || account == address(0)) revert InvalidParticipant();
        if (hasRole[organization][account][role] == enabled) return;
        hasRole[organization][account][role] = enabled;
        emit RoleChanged(organization, account, role, enabled);
    }
}
