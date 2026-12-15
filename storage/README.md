# Source File Storage

The CSV files can be loaded from S3-compatible storage instead of
`ingestion/data/raw`. Locally that storage is [RustFS](https://rustfs.com), running
in Docker. The same settings work for AWS S3, Cloudflare R2 and other S3-compatible
services.

## Start RustFS

```bash
storage/start.sh
```

The first run:

1. Adds the storage settings to `.env` at the repository root, with new random keys.
2. Starts RustFS, with its S3 API at http://127.0.0.1:9000.
3. Creates the `coverhouse` bucket and uploads the files from `ingestion/data/raw`
   to `s3://coverhouse/raw`.

From then on, dlt and Dagster read the files from the bucket. Restart Dagster if it
was running, so it reads the new settings. Running the script again changes nothing
that already exists.

To browse the files, open http://127.0.0.1:9001/rustfs/console/ and sign in with
`AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` from `.env`.

## Settings

`.env` is git-ignored, so the keys stay on this machine. Settings already set in the
environment take precedence over the file.

| Setting | Meaning |
|---|---|
| `SOURCE_FILES_URL` | Where the files are, such as `s3://coverhouse/raw`. Without it, `ingestion/data/raw` is used. |
| `AWS_ENDPOINT_URL` | The storage's address. Leave it out for AWS S3. |
| `AWS_REGION` | The bucket's region. RustFS accepts any value. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | The keys for the bucket. |

To load from the local folder again, remove `SOURCE_FILES_URL` from `.env`.

## Update the files

After regenerating the files in `ingestion/data/raw`, upload the ones that changed:

```bash
python storage/upload.py
```

With the `source_files_changed` sensor on, Dagster reloads the tables whose files
changed, as it does for the local folder.

## Stop or reset

```bash
docker compose -f storage/compose.yaml --env-file .env stop     # stop, keep the files
docker compose -f storage/compose.yaml --env-file .env down -v  # delete everything
```

The files are kept in the `coverhouse-storage_files` Docker volume. After deleting
it, `storage/start.sh` creates the bucket and uploads the files again.
