"""First pair: a pkmsg to a one-time pre-key uploaded in this connection decrypts in this connection."""

from __future__ import annotations

import asyncio

import pytest

from wa import cli
from wa.signal import SignalSession
from wa.store import Device
from wa.wabinary import Node


class AcceptingServer:
    """Stands in for the WhatsApp server: accepts the pre-key upload IQ."""

    async def request_iq(self, iq: Node, timeout: float) -> Node:
        return Node(tag="iq", attrs={"type": "result"})


@pytest.fixture
def paired(tmp_path, monkeypatch):
    """Our freshly paired device after the upload, with the SignalSession built before it, as on first pair."""
    monkeypatch.setattr(Device, "save", lambda self, path=None: None)
    device = Device.new()
    signal = SignalSession(device, signal_path=tmp_path / "ours.json")
    asyncio.run(cli._upload_prekeys(AcceptingServer(), device, signal))
    return device, signal


def phone_pkmsg(device: Device, tmp_path) -> bytes:
    """The phone's first message to us, through the bundle the server published (first uploaded pre-key)."""
    phone = SignalSession(Device.new(), signal_path=tmp_path / "phone.json")
    opk = device.one_time_prekeys[0]
    phone.install_prekey_bundle(
        "me", 7,
        registration_id=device.registration_id,
        identity_key_pub=device.identity_key.pub,
        signed_pre_key_id=device.signed_pre_key.key_id,
        signed_pre_key_pub=device.signed_pre_key.pub,
        signed_pre_key_signature=device.signed_pre_key.signature,
        pre_key_id=opk["key_id"],
        pre_key_pub=opk["pub"],
    )
    ciphertext, _ = phone.encrypt_msg("me", 7, b"history\x01")
    return ciphertext


def test_pkmsg_to_a_just_uploaded_prekey_decrypts_in_the_same_connection(paired, tmp_path):
    device, signal = paired
    assert signal.decrypt_pkmsg("phone", 0, phone_pkmsg(device, tmp_path)) == b"history"
