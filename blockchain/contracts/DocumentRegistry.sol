// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @notice Synthetic evidence only. Integrity is not legal authenticity.
contract DocumentRegistry {
    string public constant VERSION = "1.0.0";
    address public registrar;
    uint256 public registrationCount;
    mapping(bytes32 => mapping(uint256 => bytes32)) private hashes;

    error Unauthorized();
    error InvalidEvidence();
    error HashConflict();

    event DocumentRegistered(
        bytes32 indexed referenceId, uint256 indexed version, bytes32 digest, address registrar
    );

    constructor(address registrar_) {
        if (registrar_ == address(0)) revert Unauthorized();
        registrar = registrar_;
    }

    function register(bytes32 referenceId, uint256 version, bytes32 digest) external returns (bool) {
        if (msg.sender != registrar) revert Unauthorized();
        if (referenceId == bytes32(0) || version == 0 || digest == bytes32(0)) revert InvalidEvidence();
        bytes32 previous = hashes[referenceId][version];
        if (previous != bytes32(0)) {
            if (previous != digest) revert HashConflict();
            return false;
        }
        hashes[referenceId][version] = digest;
        registrationCount++;
        emit DocumentRegistered(referenceId, version, digest, msg.sender);
        return true;
    }

    function getHash(bytes32 referenceId, uint256 version) external view returns (bytes32) {
        return hashes[referenceId][version];
    }
}
