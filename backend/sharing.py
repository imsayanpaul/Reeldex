"""Public collection projections. Share credentials are never accepted by account endpoints."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, PositiveInt
from sqlalchemy.orm import Session

from backend.auth import require_user, rate_limit
from backend.database import get_db
from backend.discover import CODE, public_author, link
from backend.library import private_response
from backend.models import Collection, CollectionShare, DiscoverListing, ReelItem, User

router = APIRouter(dependencies=[Depends(private_response)])
checks = ThreadPoolExecutor(max_workers=3, thread_name_prefix="share-check")
limits = [Depends(rate_limit("share-verify", 12, 60))]


class Selection(BaseModel):
    ids: list[PositiveInt] = Field(min_length=1, max_length=10)


class ReadKey(BaseModel):
    key: str = Field(pattern=r"^rs_[a-zA-Z0-9_-]{43}$")


def owned(db, user, cid, lock=False):
    q = db.query(Collection.id).filter_by(id=cid, user_id=user.id)
    if not (q.with_for_update() if lock else q).first():
        raise HTTPException(404, "Collection unavailable.")


def members(db, cid, owner, ids):
    return dict(db.query(ReelItem.id, ReelItem.shortcode).filter(
        ReelItem.id.in_(ids), ReelItem.collection_id == cid, ReelItem.user_id == owner,
        ReelItem.status == "completed", ReelItem.shortcode.isnot(None),
        ~ReelItem.shortcode.in_(db.query(DiscoverListing.code).filter_by(withdrawn=True)),
    ).all())


def verified(db, cid, owner, ids, expected=None):
    codes = members(db, cid, owner, ids)
    db.commit()  # release the database connection during logged-out network checks
    eligible = {i: codes[i] for i in ids if i in codes and CODE.fullmatch(codes[i])
                and (expected is None or expected.get(i) == codes[i])}
    distinct = list(dict.fromkeys(eligible.values()))
    authors = dict(zip(distinct, checks.map(public_author, distinct)))
    current = members(db, cid, owner, ids)
    return [{"id": i, "code": code, "author": authors[code], "url": link(code)}
            for i, code in eligible.items() if authors[code] and current.get(i) == code]


@router.get("/collections/{cid}/share")
def status(cid: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    owned(db, user, cid)
    share = db.get(CollectionShare, cid)
    return {"active": bool(share), "ids": [row["id"] for row in share.selection] if share else []}


@router.post("/collections/{cid}/share/preview", dependencies=limits)
def preview(cid: int, body: Selection, user: User = Depends(require_user), db: Session = Depends(get_db)):
    owned(db, user, cid)
    return {"items": verified(db, cid, user.id, body.ids)}


@router.put("/collections/{cid}/share", dependencies=limits)
def create(cid: int, body: Selection, user: User = Depends(require_user), db: Session = Depends(get_db)):
    owned(db, user, cid)
    items = verified(db, cid, user.id, body.ids)
    if len(items) != len(body.ids):
        raise HTTPException(409, "Some reels are unavailable. Preview your selection again.")
    owned(db, user, cid, lock=True)
    share = db.get(CollectionShare, cid) or CollectionShare(collection_id=cid)
    key = "rs_" + secrets.token_urlsafe(32)
    share.digest = sha256(key.encode()).hexdigest()
    share.selection = [dict(id=r["id"], code=r["code"], author=r["author"]) for r in items]
    db.add(share)
    db.commit()
    return {"key": key}


@router.delete("/collections/{cid}/share")
def revoke(cid: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    owned(db, user, cid, lock=True)
    db.query(CollectionShare).filter_by(collection_id=cid).delete()
    db.commit()
    return {"active": False}


@router.post("/shared-collections/read", dependencies=limits)
def read(body: ReadKey, db: Session = Depends(get_db)):
    # The key travels in a POST body, never in a logged URL or an Authorization header.
    digest = sha256(body.key.encode()).hexdigest()
    q = db.query(CollectionShare.collection_id, CollectionShare.selection, Collection.user_id).join(
        Collection, Collection.id == CollectionShare.collection_id).filter(CollectionShare.digest == digest)
    record = q.first()
    if not record:
        raise HTTPException(404, "This share link is unavailable.")
    selected = {r["id"]: r for r in record.selection}
    items = verified(db, record.collection_id, record.user_id, list(selected),
                     {i: r["code"] for i, r in selected.items()})
    if not q.first():
        raise HTTPException(404, "This share link is unavailable.")
    return {"items": [dict(code=r["code"], author=r["author"], url=r["url"])
                      for r in items if selected[r["id"]]["author"] == r["author"]]}
