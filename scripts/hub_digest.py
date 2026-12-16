#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 小鲸鱼哒：看板巡检摘要 —— 只采集「巡检 + cron 告警」这一小块，给日报用
# 用法：python3 scripts/hub_digest.py        → 人读文本
#       python3 scripts/hub_digest.py --json → JSON（调试）
# 注意：这里刻意不调 collect_time/collect_money/collect_docs，避免每次扫全盘文档

import sys, json, re, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
# docs_hub 住在 cockpit/（或你把它拷到了 scripts/ 旁边）
for p in (HERE, HERE.parent / "cockpit"):
    sys.path.insert(0, str(p))
import docs_hub

RANK = {'red': 0, 'yellow': 1, 'green': 2}
MARK = {'red': '红', 'yellow': '黄', 'green': '绿'}


def patrol_today():
    """today_patrol 会把 bvid 非 BV 的守卫元信息行也计一趟，这里拆开给准数"""
    today = datetime.date.today().strftime('%Y-%m-%d')
    real = meta = 0
    for p in [docs_hub.HERMES / 'bili' / 'night_log.json',
              docs_hub.HERMES / 'profiles' / 'glm' / 'bili' / 'night_log.json']:
        if not p.exists():
            continue
        try:
            for it in json.loads(p.read_text(encoding='utf-8')):
                if str(it.get('date') or '')[:10] != today:
                    continue
                if str(it.get('bvid') or '').startswith('BV'):
                    real += 1
                else:
                    meta += 1
        except Exception:
            pass
    return {'real': real, 'meta': meta}


def recent_alerts(alerts, hours=48):
    """只留近 N 小时内的执行失败；旧的陈年失败不反复报"""
    cutoff = (datetime.date.today() - datetime.timedelta(days=max(1, hours // 24))).strftime('%Y-%m-%d')
    out = []
    for a in alerts:
        det = str(a.get('detail') or '')
        if '执行失败' in str(a.get('title') or ''):
            m = re.search(r'(\d{4}-\d{2}-\d{2})', det)
            if not m or m.group(1) < cutoff:
                continue
        out.append(a)
    return out


def collect():
    profs = docs_hub.profiles()
    cron = docs_hub.collect_cron(profs)
    bili = docs_hub.collect_bili()
    checks = docs_hub.collect_checks(profs, cron, bili)
    return {
        'at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
        'checks': checks,
        'cron_alerts': recent_alerts(cron.get('alerts') or []),
        'patrol_today': patrol_today(),
        'kpi': {
            'alive_jobs': cron['alive'], 'all_jobs': cron['total'],
            'today_patrol': bili['today_patrol'],
            'today_reads': bili['today_reads'], 'today_writes': bili['today_writes'],
            'watch_left': bili['watch_left'],
        },
    }


def main():
    d = collect()
    if '--json' in sys.argv:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return
    items = sorted(d['checks'], key=lambda c: RANK.get(c['level'], 3))
    red = [c for c in items if c['level'] == 'red']
    yellow = [c for c in items if c['level'] == 'yellow']
    print('看板巡检 %s' % d['at'])
    print('需注意 %d 项（红 %d / 黄 %d），共 %d 项'
          % (len(red) + len(yellow), len(red), len(yellow), len(items)))
    print()
    for c in items:
        tag = MARK.get(c['level'], '?')
        print('[%s] %s' % (tag, c['title']))
        if c.get('detail'):
            print('     %s' % c['detail'])
    print()
    k = d['kpi']
    pt = d['patrol_today']
    print('cron 存活 %d/%d ｜ 今日夜巡 %d 条（真实视频 %d / 元信息 %d，上限按真实视频算 4 趟）'
          % (k['alive_jobs'], k['all_jobs'], k['today_patrol'], pt['real'], pt['meta']))
    print('今日读 %d 写 %d ｜ 稍后再看剩 %d'
          % (k['today_reads'], k['today_writes'], k['watch_left']))
    al = [a for a in d['cron_alerts'] if a.get('level') in ('red', 'yellow')]
    if al:
        print()
        print('cron 告警（只含近 48 小时的失败）：')
        for a in al:
            print('[%s] %s' % (MARK.get(a.get('level'), '?'), a.get('title')))
            if a.get('detail'):
                print('     %s' % a['detail'])
    print()
    print('背景（写简报时别误报）：')
    print('- minimax profile 已退役当副手，它名下的 paused 任务属正常态，不算故障。')
    print('- 「今日夜巡记录」原始计数含守卫元信息行，以「真实视频」数为准。')
    print('- 8788 看板本身由 cron 每 2 小时重生成，不需要人去看页面。')


if __name__ == '__main__':
    main()
