import argparse
import base64
import binascii
import hashlib
import random
import sys
from typing import Tuple
from uuid import UUID

from Crypto.PublicKey import ECC
from Crypto.Signature import eddsa


def ed25519_key_gen(seed_str: str) -> Tuple[str, str]:
    """
    generate ed25519 key pair
    :param seed_str: string for seeding
    :return: tuple of string for public and private key in PEM format
    """
    hash_obj = hashlib.sha256(seed_str.encode("utf-8"))
    key = ECC.construct(curve="ed25519", seed=hash_obj.digest())
    private = key.export_key(format="PEM", passphrase=seed_str, protection="PBKDF2WithHMAC-SHA512AndAES128-CBC")
    public = key.public_key().export_key(format="PEM")
    return public, private


def ed25519_sign_message(key_str: str, passphrase: str, msg: str) -> str:
    """
    sign the message
    :param key_str: string of private key in PEM format
    :param passphrase: passphrase
    :param msg: message will be signed
    :return: base64 string of signed message
    """
    key = ECC.import_key(encoded=key_str, passphrase=passphrase)
    signer = eddsa.new(key, mode="rfc8032")
    hash_obj = hashlib.sha512(msg.encode("utf-8"))
    signed_msg = signer.sign(hash_obj.digest())
    signed_msg_b64 = base64.b64encode(signed_msg)
    return signed_msg_b64.decode("utf-8")


def ed25519_verify_message(key_str: str, origin_msg: str, signed_msg: str) -> bool:
    """
    verify the signature
    :param key_str: string of public key in PEM format
    :param origin_msg: origin message string
    :param signed_msg: signed message string stored in base64
    :return: true or false
    """
    try:
        key = ECC.import_key(encoded=key_str, curve_name="ed25519")
        verifier = eddsa.new(key, mode="rfc8032")
        origin_bytes = hashlib.sha512(origin_msg.encode("utf-8"))
        signed_bytes = base64.b64decode(signed_msg)
        verifier.verify(origin_bytes.digest(), signed_bytes)
        return True
    except binascii.Error:
        return False
    except TypeError:
        return False
    except ValueError:
        return False


def create_seeded_uuid4(seed_string: str) -> UUID:
    """
    Creates a reproducible UUID v4 from a seeding string.

    Args:
        seed_string (str): The string to use as a seed for random number generation.
    Returns:
        uuid.UUID: A version 4 UUID deterministically generated from the seed.
    """
    # Create a seeded Random instance
    seeded_rng = random.Random(seed_string)
    # Generate 128 random bits using the seeded RNG
    random_bits = seeded_rng.getrandbits(128)
    # Create a UUID v4 from these bits
    seeded_uuid = UUID(int=random_bits, version=4)
    return seeded_uuid


def main():
    parser = argparse.ArgumentParser(description="licence helper")
    parser.add_argument("-n", "--name", type=str, required=True, help="app name")
    parser.add_argument("-u", "--uuid", action="store_true", help="create uuid-v4")
    parser.add_argument("-g", "--generate", action="store_true", help="generate key pair")
    parser.add_argument("-s", "--sign", action="store_true", help="sign the message")
    parser.add_argument("-m", "--message", type=str, help="message need to be signed")
    parser.add_argument("-v", "--verify", action="store_true", help="verify the signed the message")
    parser.add_argument("-i", "--signed-message", type=str, help="message need to be signed")

    args = parser.parse_args()
    app_name = args.name
    if args.uuid:
        print(create_seeded_uuid4(app_name).__str__().upper())
    elif args.generate:
        public, private = ed25519_key_gen(app_name)
        with open(f"{app_name}_public.pem", "w") as f:
            f.write(public)
        with open(f"{app_name}_private.pem", "w") as f:
            f.write(private)
    elif args.sign:
        if args.message is None:
            parser.error("-m/--message is required when using --sign")
        message = args.message
        with open(f"{app_name}_private.pem", "r") as f:
            private = f.read()
        signed_message = ed25519_sign_message(private, app_name, message)
        print(signed_message)
    elif args.verify:
        if args.message is None or args.signed_message is None:
            parser.error("-m/--message and -i/--signed-message is required when using --verify")
        message = args.message
        signed_message = args.signed_message
        with open(f"{app_name}_public.pem", "r") as f:
            public = f.read()
        verify = ed25519_verify_message(public, message, signed_message)
        print(verify)
    else:
        print("No action")

    return 0


if __name__ == "__main__":
    sys.exit(main())
