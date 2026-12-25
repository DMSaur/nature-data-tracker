"""Optional offline Argos English → Chinese title cache."""
import re
import sys
from pathlib import Path

MODEL = Path(__file__).resolve().parents[1] / 'cache' / 'translate'
REVIEWED = {
    's41597-026-09150-7':'木荷（山茶科）的染色体级单倍型分辨基因组组装与注释',
    's41597-026-08426-2':'椰子黑头毛虫重要寄生蜂 Goniozus nephantidis 的染色体级基因组组装',
    's41597-026-09005-1':'东北太平洋从表层至深层的深度测序宏基因组与逾千个基因组草图',
    's41597-026-09153-4':'CrossRow：模拟室内犯罪现场的多模态、多焦点法证成像与激光雷达数据集',
    's41597-026-08381-y':'AGBref：全球森林地上生物量参考数据集',
    's41597-026-08759-y':'脑转移瘤纵向磁共振影像开放数据集（11,000 次检查）',
    's41597-026-09117-8':'用于不同工况、故障类型与严重程度下故障诊断的行星齿轮箱数据集',
    's41597-026-08674-2':'从病例报告提取的结构化临床病例叙述与问答对大规模数据集',
    's41597-026-08209-9':'子宫内膜异位病灶自动分割超声基准数据集',
    's41597-026-09122-x':'针对猴痘病毒从头生成的小分子数据集',
    's41597-026-09152-5':'石英岩块探测用高分辨率多波束测深与后向散射标注数据集',
    's41597-026-08757-0':'利用人工智能整合美国弗吉尼亚州数据中心多属性时序开放数据',
    's41597-026-08880-y':'出土铁钉腐蚀分析用多曝光中子断层成像数据集',
    's41597-026-08911-8':'用于数据中心电力基础设施异常检测的合成数据集',
    's41597-026-09121-y':'中国南方多任务森林清查的多平台多模态数据集',
    's41597-026-08982-7':'以经常运动者为主、无已知糖代谢障碍的成年人连续血糖、心电图与生活方式多模态数据集',
    's41597-026-09126-7':'西班牙全国健康调查统一口径微观数据及可比性评级（2006—2023年）',
    's41597-026-09130-x':'基于理论构建的自然情境社会认知参考数据集',
    's41597-026-08785-w':'阿富汗考古遗址盗掘识别与跨地区监测的多时相 RGB 卫星数据集',
    's41597-026-08913-6':'ISIMIP3a 全球观测网络历史与反事实河流流量偏差校正模拟数据',
    's41586-026-11536-x':'描述符引导的钙钛矿与铜铟镓硒叠层电池配位工程',
    's41597-026-09114-x':'鹿角菇（Lyophyllum decastes）的染色体级基因组组装与注释',

's41597-025-06146-7':'中国数字供给表、使用表与投入产出表（2000—2020年）',
's41597-025-06377-8':'英国多区域投入产出数据集（2017—2022年）',
's41597-025-06363-0':'中国20类塑料的动态存量与流量数据集（1978—2022年）',
's41597-026-07977-8':'经居民消费调整的中国连续多区域投入产出表（2000—2020年）',
's41597-026-08575-4':'基于文本和专家数据的二维政党立场面板',
's41597-026-08701-2':'KOTAX：与韩国上市公司财税面板数据关联的企业信息披露语料库',
's41597-026-08721-y':'用于研究人类分娩机制与预测早产的孕妇子宫肌电信号数据集',
's41597-026-08882-w':'全球500个市场的短租入住率每日时间序列（2017—2022年）',
's41597-026-09041-x':'利用 XGBoost 和1942—1988年经济地图重建瑞典历史耕地分布',
's41597-026-08791-y':'共享社会经济路径下能源技术资本成本的未来情景',
's41597-026-09071-5':'基于空间分层有序多项模型估计中低收入国家各地区的饮水、环境卫生和个人卫生服务覆盖情况',
}

def clean(doi, title, zh):
    if doi.split('/')[-1] in REVIEWED:
        return REVIEWED[doi.split('/')[-1]]
    zh = zh.strip().rstrip('。.').replace(' -- -- ',' — ').replace('投入-产出','投入产出')
    if re.search(r'panel (data|survey)|longitudinal panel', title,re.I):
        zh = zh.replace('小组数据','面板数据').replace('小组调查','追踪调查')
    if re.search('input[-– ]output',title,re.I):
        zh = zh.replace('输入输出','投入产出').replace('投入和产出','投入产出')
    genome = re.fullmatch(r'(?:A |The )?chromosom(?:e|al)[ -](?:level|scale) genome assembly (and annotation )?(?:of|for) (.+)',title,re.I)
    if genome:
        return genome[2] + ' 的染色体级基因组组装' + ('与注释' if genome[1] else '')
    if '<unk>' in zh or len(zh)<len(title)*0.13:
        return ''
    if not re.search('[一-鿿]', zh) or re.search(r'(.{2,12})\1{3,}',zh):
        return ''
    return re.sub(r'(?<!\d),|,(?!\d)','，',zh)

def fill(rows, cache, log):
    import os
    if os.environ.get('NDT_SKIP_TRANSLATE')=='1':return
    from . import glm_translate
    if glm_translate.config().get('enabled'):
        try:
            glm_translate.fill(rows, cache, log)
        except (ValueError, OSError, KeyError):
            log('GLM 配置未就绪，保留原译文')
        return
    missing = [(r['doi'], r['title']) for r in rows if r['doi'] not in cache]
    if not missing or not (MODEL/'model').is_dir():
        return
    sys.path.insert(0,str(MODEL/'libs'))
    try:
        import ctranslate2
        import sentencepiece
        sp = sentencepiece.SentencePieceProcessor(model_file=str(MODEL/'sentencepiece.model'))
        engine = ctranslate2.Translator(str(MODEL/'model'),compute_type='int8',intra_threads=2)
        for i in range(0,len(missing),32):
            batch = missing[i:i+32]
            results = engine.translate_batch([sp.encode(t,out_type=str) for _,t in batch],beam_size=1,max_decoding_length=96)
            for (doi,title), result in zip(batch,results):
                zh = ''.join(result.hypotheses[0]).replace('▁',' ')
                cache[doi] = clean(doi,title,zh)
        log(f'  已处理 {len(missing)} 篇新标题')
    except Exception as exc:
        log(f'  离线翻译暂不可用，保留原题：{exc}')
    finally:
        sys.path.pop(0)
