# SecuAgentOS VM root SSH access

The x86-64 cloud VM image and the integrated installer both provision the explicitly approved Ed25519 public key from `tools/vm/root-authorized-keys` into the guest root account.

## Access policy

- Root SSH access is public-key-only: `PermitRootLogin prohibit-password`.
- Password and keyboard-interactive SSH authentication are disabled.
- The guest stores the key in `/root/.ssh/authorized_keys` with mode `0600`; the directory is root-owned and restricted. A one-time high-entropy random root password hash is generated during image creation to ensure the account is not locked; its plaintext is discarded, and SSH password authentication remains disabled.
- The SSH service is enabled during first boot / installation.
- No private key, password, or deploy credential is included in the repository.
- Anyone holding the matching private key can obtain root access to images built from this repository. Remove or rotate the public key when the external developer's access should end, then rebuild and redistribute the image.

## QEMU access

The default QEMU user-mode network is NAT-isolated. The QEMU launcher binds guest port 22 only to host loopback at `127.0.0.1:2222`. Change the local port with `SECUAGENTOS_SSH_HOST_PORT`. Connect with:

```sh
ssh -p 2222 root@127.0.0.1
```

For Proxmox or another hypervisor using a bridged VM NIC, connect to the guest's assigned IP:

```sh
ssh root@<guest-ip>
```

Do not expose port 22 directly to the public Internet. Restrict it to the developer's source IP or a VPN/security group.

## Validation

Run `sh tools/vm/tests/test-root-ssh-access.sh` to validate the key format and image-provisioning contracts. The QEMU workflow runs this check before Foundation service tests. Full SSH login validation still requires booting the generated image and testing with the corresponding private key.
