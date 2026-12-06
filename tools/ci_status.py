"""Compact CI status, separate from engineering decisions and fabrication.

Publish only on the development branch, using the tested SHA and a normal
fast-forward push. Never execute artifact contents or overwrite newer work.
"""
import json
import os
import re
import subprocess
from pathlib import Path
from ci_select import ALL
from rev10_ic_budget import audit
from xml.etree import ElementTree as ET

BRANCH = "rev10/development"
REF = "refs/heads/" + BRANCH
JSON_PATH = "docs/CI_STATUS.json"
MD_PATH = "docs/CI_STATUS.md"
NETLISTS = {
    "reference_72": "flags72-atx-netlist.xml",
    "candidate_70": "flags70-atx-sixmux-netlist.xml",
    "candidate_67": "raster67-netlist.xml",
}
RESULTS = {"success", "failure", "cancelled", "skipped"}

def inventory(root, results):
    """Only report actual audited XML for explicitly identified designs."""
    if results.get("inventory") != "success":
        return None
    counts = {}
    for name, filename in NETLISTS.items():
        p = root / "rev10-inventory" / filename
        if p.is_file():
            chips, other = audit(ET.parse(p).getroot())
            counts[name] = {"netlist": filename, "ics": sum(chips.values()),
                            "types": len(chips), "other_refs": dict(other)}
    return counts or None

def metadata(env):
    if env["GITHUB_REF"] != REF:
        raise ValueError("publication restricted to development")
    sha = env["GITHUB_SHA"]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("invalid SHA")
    out = dict(sha=sha, branch=BRANCH, repository=env["GITHUB_REPOSITORY"],
               run_id=int(env["GITHUB_RUN_ID"]), run_number=int(env["GITHUB_RUN_NUMBER"]),
               attempt=int(env["GITHUB_RUN_ATTEMPT"]))
    if any(out[k] < 1 for k in ("run_id","run_number","attempt")):
        raise ValueError("invalid run metadata")
    return out

def snapshot(meta, needs, selected, report):
    rows = {m: needs[m]["result"] for m in ALL}
    plan = needs["plan"]["result"]
    consolidate = needs["consolidate"]["result"]
    if not set(rows.values()) | {plan, consolidate} <= RESULTS:
        raise ValueError("unexpected result")
    valid = (isinstance(selected, list) and all(isinstance(x,str) for x in selected)
             and len(selected)==len(set(selected)) and set(selected)<=set(ALL))
    report_ok = (isinstance(report,dict) and report.get("sha")==meta["sha"]
                 and str(report.get("run_id"))==str(meta["run_id"])
                 and str(report.get("attempt"))==str(meta["attempt"])
                 and report.get("selected")==selected and report.get("results")==rows
                 and report.get("fabrication_approved") is False
                 and isinstance(report.get("evidence"),dict)
                 and isinstance(report.get("missing_required_evidence"),list))
    if "cancelled" in [plan, consolidate, *rows.values()]:
        outcome = "cancelled"
    elif not valid or plan!="success" or consolidate=="failure" or "failure" in rows.values():
        outcome = "failure"
    elif not report_ok or consolidate!="success":
        outcome = "unavailable"
    elif not selected:
        outcome = "no_modules"
    elif (report.get("success") is True and not report["missing_required_evidence"]
          and all(v==("success" if k in selected else "skipped") for k,v in rows.items())):
        outcome = "success"
    else:
        outcome = "failure"
    out = {**meta, "validation_status": outcome, "plan": plan,
           "consolidate": consolidate, "selected": selected if valid else [],
           "results": rows, "full_regression": valid and set(selected)==set(ALL),
           "report_verified": bool(report_ok),
           "evidence_files": len(report["evidence"]) if report_ok else None,
           "missing_required_evidence": report["missing_required_evidence"] if report_ok else None,
           "fabrication_approved": False}
    if report_ok and rows["inventory"]=="success":
        counts = report.get("netlist_counts")
        if isinstance(counts, dict):
            out["netlist_counts"] = counts
    return out

def order(run):
    return (run["run_number"], run["attempt"])

def update(previous, current):
    if previous is not None:
        if previous.get("schema_version")!=1 or previous.get("branch")!=BRANCH:
            raise ValueError("unexpected previous status schema/branch")
        old = previous["latest"]
        if old["repository"]!=current["repository"]:
            raise ValueError("repository mismatch")
        if order(current)<=order(old):
            return None
    prev = previous or {}
    success = current["validation_status"]=="success"
    return dict(schema_version=1, branch=BRANCH, latest=current,
        last_success=current if success else prev.get("last_success"),
        last_full_success=current if success and current["full_regression"] else prev.get("last_full_success"),
        last_inventory=({"sha":current["sha"],"run_id":current["run_id"],
                         "run_number":current["run_number"],"attempt":current["attempt"],
                         "counts":current["netlist_counts"]}
                        if current.get("netlist_counts") else prev.get("last_inventory")),
        fabrication_approved=False)

def render(status):
    r=status["latest"]
    url="https://github.com/"+r["repository"]+"/actions/runs/"+str(r["run_id"])
    def last(key):
        x=status.get(key)
        return f"#{x['run_number']} / tentativa {x['attempt']} / {x['sha'][:12]}" if x else "ainda não registrada"
    lines=["# ISA-1 — estado automático da CI","",
           "Gerado por GitHub Actions. Não editar manualmente; decisões em HANDOFF/ENGINEERING_LOG.",
           "",f"- Branch: {BRANCH}",f"- Execução: [#{r['run_number']}]({url}) / tentativa {r['attempt']}",
           f"- SHA validado: \`{r['sha']}\`",f"- Resultado da validação: **{r['validation_status'].upper()}**",
           f"- Escopo: {'completo' if r['full_regression'] else 'parcial'}",
           f"- Evidências: {r['evidence_files'] if r['evidence_files'] is not None else 'indisponíveis'}",
           f"- Evidências obrigatórias ausentes: {r['missing_required_evidence']}",
           f"- Último sucesso: {last('last_success')}",
           f"- Última regressão completa aprovada: {last('last_full_success')}",
           "- Fabricação: **BLOCKED**","",
           "| Módulo | Resultado |","|---|---|",
           f"| plan | {r['plan']} |"]
    lines += [f"| {m} | {r['results'][m]} |" for m in ALL]
    lines += [f"| consolidate | {r['consolidate']} |","",
              "## Última contagem de CIs observada em XML exportado",""]
    inv=status.get("last_inventory")
    if inv:
        lines += [f"SHA: \`{inv['sha']}\` / execução #{inv['run_number']} / tentativa {inv['attempt']}.",
                  "Pode pertencer a revisão anterior; não implica promoção do candidato.","",
                  "| Projeto | CIs | Tipos |","|---|---:|---:|"]
        for name,x in sorted(inv["counts"].items()):
            lines.append(f"| {name} | {x['ics']} | {x['types']} |")
    else:
        lines.append("Ainda não disponível.")
    lines += ["","Este arquivo descreve a consolidação dos testes, não a conclusão do próprio job de publicação.",
              "Conferir HEAD, checks e tentativa na API. Execução cancelada antes da publicação pode deixar este arquivo desatualizado.",
              "As evidências detalhadas continuam nos artefatos e logs da execução.",""]
    return "\n".join(lines)

def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()

def documentation_only(paths):
    return all(p.startswith("docs/") or p in ("AGENTS.md","README.md") for p in paths)

def safe_tip(tested, tip):
    if subprocess.run(["git","merge-base","--is-ancestor",tested,tip]).returncode:
        return False
    # Every intervening commit, not merely the final tree diff. Reject
    # merges and technical changes even if subsequently reverted.
    commits=git("rev-list","--first-parent",f"{tested}..{tip}").splitlines()
    parent=tip
    for c in commits:
        if c!=parent:
            return False
        chain=git("rev-list","--parents","-n","1",c).split()
        if len(chain)!=2:
            return False
        parent=chain[1]
        paths=git("diff","--no-renames","--name-only","-z",parent,c).split("\0")
        if not documentation_only([p for p in paths if p]):
            return False
    return parent==tested

def publish(current):
    tested=current["sha"]
    if git("rev-parse","HEAD")!=tested:
        raise ValueError("checkout SHA differs from validated SHA")
    git("config","user.name","github-actions[bot]")
    git("config","user.email","41898282+github-actions[bot]@users.noreply.github.com")
    for _ in range(3):
        git("fetch","--no-tags","origin",REF)
        tip=git("rev-parse","FETCH_HEAD")
        if not safe_tip(tested,tip):
            print("SKIP: newer technical HEAD or divergent history; do not publish stale status")
            return
        found=subprocess.run(["git","cat-file","-e",f"{tip}:{JSON_PATH}"],capture_output=True)
        previous=json.loads(git("show",f"{tip}:{JSON_PATH}")) if found.returncode==0 else None
        status=update(previous,current)
        if status is None:
            print("SKIP: status already current or newer")
            return
        git("checkout","--detach",tip)
        Path(JSON_PATH).write_text(json.dumps(status,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        Path(MD_PATH).write_text(render(status),encoding="utf-8")
        git("add","--",JSON_PATH,MD_PATH)
        git("commit","-m",f"docs(ci): record validation #{current['run_number']} attempt {current['attempt']}")
        # No force: competing push fails safely. Re-evaluate actual branch
        # and regenerate against its current status rather than rebasing.
        result=subprocess.run(["git","push","origin",f"HEAD:{REF}"])
        if result.returncode==0:
            print("Published",git("rev-parse","HEAD"))
            return
    raise RuntimeError("status publication failed after three guarded attempts")

def main():
    meta=metadata(os.environ)
    needs=json.loads(os.environ["RESULTS"])
    selected=json.loads(os.environ.get("SELECTED") or "[]")
    p=Path("status-input/validation.json")
    report=json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    publish(snapshot(meta,needs,selected,report))

if __name__=="__main__":
    main()
