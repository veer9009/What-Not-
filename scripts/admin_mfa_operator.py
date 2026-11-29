"""Trusted offline ceremony; never pass challenges/keys in command arguments.

Use an authenticated restricted operator shell after independent identity checks.
No command creates/promotes users, issues sessions or bypasses authenticator login.
"""
from pathlib import Path
import argparse,getpass,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from sqlalchemy import create_engine,select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.models import User
from app.models.admin_mfa import AdminMfaCredential,AdminMfaChallenge
from app.services.admin_mfa import AdminMfaService,ready,seal,unseal,audit,revoke_all


def rotate_keys(session,settings):
    ready(settings);count=0
    users=session.scalars(select(User).where(User.role=='ADMIN').order_by(User.id).with_for_update()).all()
    for user in users:
        cred=session.scalar(select(AdminMfaCredential).where(AdminMfaCredential.user_id==user.id).with_for_update())
        if cred and cred.key_id!=settings.mfa_active_key:
            plain=unseal(settings,user.id,cred.generation,cred.key_id,cred.ciphertext)
            cred.key_id,cred.ciphertext=seal(settings,user.id,cred.generation,plain)
            count+=1
        rows=session.scalars(select(AdminMfaChallenge).where(AdminMfaChallenge.user_id==user.id,AdminMfaChallenge.ciphertext.is_not(None)).with_for_update()).all()
        for row in rows:
            if row.key_id==settings.mfa_active_key:continue
            plain=unseal(settings,user.id,row.pending_generation,row.key_id,row.ciphertext)
            row.key_id,row.ciphertext=seal(settings,user.id,row.pending_generation,plain)
        audit(session,user.id,'MFA_KEYS_ROTATED',operator=True)
    return count


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['authorize-enrollment','reset','suspend','rotate-keys'])
    parser.add_argument('--database-name',required=True)
    parser.add_argument('--user-id',type=int)
    parser.add_argument('--reference',help='Non-sensitive dual-control identity/authorization reference')
    args=parser.parse_args();settings=Settings();ready(settings)
    url=make_url(settings.database_url.get_secret_value())
    if url.database!=args.database_name:raise ValueError('Database confirmation mismatch')
    if args.action!='rotate-keys' and (not args.user_id or not args.reference or not 10<=len(args.reference.strip())<=200):
        raise ValueError('Explicit administrator and authorization reference required')
    challenge=getpass.getpass('Exact fresh browser enrollment challenge (hidden): ') if args.action=='authorize-enrollment' else None
    engine=create_engine(url,hide_parameters=True,connect_args={'options':'-c TimeZone=UTC -c lock_timeout=5000 -c statement_timeout=30000'})
    try:
        with Session(engine) as session,session.begin():
            if args.action=='rotate-keys':rotate_keys(session,settings)
            else:
                user=session.scalar(select(User).where(User.id==args.user_id).with_for_update())
                if not user or user.role!='ADMIN':raise ValueError('Intended administrator not found')
                if args.action=='authorize-enrollment':
                    if not AdminMfaService(session,settings).authorize_bootstrap(user.id,challenge,args.reference):raise ValueError('Bootstrap authorization refused')
                elif args.action=='reset':
                    if not AdminMfaService(session,settings).reset(user,reference=args.reference):raise ValueError('Reset refused')
                else:
                    user.is_active=False;revoke_all(session,user.id);audit(session,user.id,'ADMIN_SUSPENDED',args.reference,operator=True)
        print('Authorized operation committed. No session or authentication proof was issued.')
    finally:engine.dispose()

if __name__=='__main__':
    try:main()
    except Exception:
        print('Operator operation failed; private details suppressed.',file=sys.stderr)
        sys.exit(1)
