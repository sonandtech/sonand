import boto3
from moto import mock_aws

from app.core.storage import LocalStorage, S3Storage


async def test_s3_storage_roundtrip():
    with mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="anexos")
        st = S3Storage("anexos", region="us-east-1")
        key = await st.save(b"conteudo" * 10000, prefix="t7/tickets/1")
        assert key.startswith("t7/tickets/1/")
        data = b"".join([c async for c in st.open(key)])
        assert data == b"conteudo" * 10000
        await st.delete(key)


async def test_local_storage_rejects_path_traversal(tmp_path):
    st = LocalStorage(str(tmp_path))
    key = await st.save(b"x", prefix="t1/tickets/1")
    assert b"".join([c async for c in st.open(key)]) == b"x"
    try:
        [c async for c in st.open("../../etc/passwd")]
        raise AssertionError("deveria recusar")
    except ValueError:
        pass
