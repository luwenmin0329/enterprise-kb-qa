import { computed, reactive } from 'vue'

// ============ 商城演示数据（非真实在售商品） ============

// 商品列表：id / 名称 / 价格(元) / 分类 / 标签 / 缩略图底色
export const products = [
  { id: 'P0001', name: '女士法式碎花连衣裙', price: 259.0, category: '服饰鞋包', image_url: '/api/shop/images/P0001.jpg', tag: '' },
  { id: 'P0002', name: '男士休闲直筒牛仔裤', price: 189.0, category: '服饰鞋包', image_url: '/api/shop/images/P0002.jpg', tag: '' },
  { id: 'P0003', name: '儿童轻便运动鞋', price: 129.0, category: '服饰鞋包', image_url: '/api/shop/images/P0003.jpg', tag: '' },
  { id: 'P0004', name: '慵懒风针织开衫', price: 159.0, category: '服饰鞋包', image_url: '/api/shop/images/P0004.jpg', tag: '' },
  { id: 'P0005', name: '蓝牙降噪耳机', price: 399.0, category: '3C数码', image_url: '/api/shop/images/P0005.jpg', tag: '' },
  { id: 'P0006', name: '65W氮化镓充电器', price: 129.0, category: '3C数码', image_url: '/api/shop/images/P0006.jpg', tag: '' },
  { id: 'P0007', name: '14英寸轻薄笔记本', price: 4299.0, category: '3C数码', image_url: '/api/shop/images/P0007.jpg', tag: '' },
  { id: 'P0008', name: '智能手环8代', price: 249.0, category: '3C数码', image_url: '/api/shop/images/P0008.jpg', tag: '' },
  { id: 'P0009', name: '北欧陶瓷马克杯', price: 49.9, category: '家居生活', image_url: '/api/shop/images/P0009.jpg', tag: '' },
  { id: 'P0010', name: 'ins风玻璃花瓶', price: 89.0, category: '家居生活', image_url: '/api/shop/images/P0010.jpg', tag: '' },
  { id: 'P0011', name: '骨瓷餐具20头套装', price: 299.0, category: '家居生活', image_url: '/api/shop/images/P0011.jpg', tag: '' },
  { id: 'P0012', name: '记忆棉护颈枕', price: 199.0, category: '家居生活', image_url: '/api/shop/images/P0012.jpg', tag: '' },
  { id: 'P0013', name: '智利车厘子', price: 158.0, category: '食品生鲜', image_url: '/api/shop/images/P0013.jpg', tag: '' },
  { id: 'P0014', name: '冷冻黑虎虾', price: 99.0, category: '食品生鲜', image_url: '/api/shop/images/P0014.jpg', tag: '' },
  { id: 'P0015', name: '每日坚果礼盒', price: 89.9, category: '食品生鲜', image_url: '/api/shop/images/P0015.jpg', tag: '' },
  { id: 'P0016', name: '修护面部精华', price: 219.0, category: '美妆个护', image_url: '/api/shop/images/P0016.jpg', tag: '' },
  { id: 'P0017', name: '清爽防晒霜SPF50+', price: 99.0, category: '美妆个护', image_url: '/api/shop/images/P0017.jpg', tag: '' },
  { id: 'P0018', name: '声波电动牙刷', price: 269.0, category: '美妆个护', image_url: '/api/shop/images/P0018.jpg', tag: '' },
  { id: 'P0019', name: '316不锈钢保温杯', price: 79.0, category: '家居生活', image_url: '/api/shop/images/P0019.jpg', tag: '' },
  { id: 'P0020', name: '多功能电脑双肩包', price: 139.0, category: '服饰鞋包', image_url: '/api/shop/images/P0020.jpg', tag: '' },
  { id: 'P0021', name: '男士休闲夹克', price: 490.8, category: '服饰鞋包', image_url: '/api/shop/images/P0021.jpg', tag: '' },
  { id: 'P0022', name: '女士针织开衫', price: 262.8, category: '服饰鞋包', image_url: '/api/shop/images/P0022.jpg', tag: '' },
  { id: 'P0023', name: '儿童纯棉T恤', price: 74.6, category: '服饰鞋包', image_url: '/api/shop/images/P0023.jpg', tag: '' },
  { id: 'P0024', name: '男士商务衬衫', price: 219.5, category: '服饰鞋包', image_url: '/api/shop/images/P0024.jpg', tag: '' },
  { id: 'P0025', name: '女士半身裙', price: 246.1, category: '服饰鞋包', image_url: '/api/shop/images/P0025.jpg', tag: '' },
  { id: 'P0026', name: '运动速干短裤', price: 126.2, category: '服饰鞋包', image_url: '/api/shop/images/P0026.jpg', tag: '' },
  { id: 'P0027', name: '女士针织毛衣', price: 194.1, category: '服饰鞋包', image_url: '/api/shop/images/P0027.jpg', tag: '' },
  { id: 'P0028', name: '男士休闲裤', price: 206.2, category: '服饰鞋包', image_url: '/api/shop/images/P0028.jpg', tag: '' },
  { id: 'P0029', name: '儿童运动套装', price: 132.4, category: '服饰鞋包', image_url: '/api/shop/images/P0029.jpg', tag: '' },
  { id: 'P0030', name: '女士真丝围巾', price: 413.8, category: '服饰鞋包', image_url: '/api/shop/images/P0030.jpg', tag: '' },
  { id: 'P0031', name: '男士皮带', price: 148.9, category: '服饰鞋包', image_url: '/api/shop/images/P0031.jpg', tag: '' },
  { id: 'P0032', name: '女士帆布包', price: 187.4, category: '服饰鞋包', image_url: '/api/shop/images/P0032.jpg', tag: '' },
  { id: 'P0033', name: '男士羽绒服', price: 822.8, category: '服饰鞋包', image_url: '/api/shop/images/P0033.jpg', tag: '' },
  { id: 'P0034', name: '女士风衣', price: 626.6, category: '服饰鞋包', image_url: '/api/shop/images/P0034.jpg', tag: '' },
  { id: 'P0035', name: '儿童帆布鞋', price: 144.9, category: '服饰鞋包', image_url: '/api/shop/images/P0035.jpg', tag: '' },
  { id: 'P0036', name: '运动跑步鞋', price: 382.4, category: '服饰鞋包', image_url: '/api/shop/images/P0036.jpg', tag: '' },
  { id: 'P0037', name: '女士高跟鞋', price: 488.7, category: '服饰鞋包', image_url: '/api/shop/images/P0037.jpg', tag: '' },
  { id: 'P0038', name: '男士休闲运动鞋', price: 307.6, category: '服饰鞋包', image_url: '/api/shop/images/P0038.jpg', tag: '' },
  { id: 'P0039', name: '女士手提包', price: 391.9, category: '服饰鞋包', image_url: '/api/shop/images/P0039.jpg', tag: '' },
  { id: 'P0040', name: '男士钱包', price: 133.4, category: '服饰鞋包', image_url: '/api/shop/images/P0040.jpg', tag: '' },
  { id: 'P0041', name: '无线蓝牙鼠标', price: 175.9, category: '3C数码', image_url: '/api/shop/images/P0041.jpg', tag: '' },
  { id: 'P0042', name: '机械键盘87键', price: 336.8, category: '3C数码', image_url: '/api/shop/images/P0042.jpg', tag: '' },
  { id: 'P0043', name: 'USB-C扩展坞', price: 294.4, category: '3C数码', image_url: '/api/shop/images/P0043.jpg', tag: '' },
  { id: 'P0044', name: '便携显示器15.6寸', price: 746.3, category: '3C数码', image_url: '/api/shop/images/P0044.jpg', tag: '' },
  { id: 'P0045', name: '无线充电器15W', price: 118.8, category: '3C数码', image_url: '/api/shop/images/P0045.jpg', tag: '' },
  { id: 'P0046', name: '蓝牙耳机Pro版', price: 564.6, category: '3C数码', image_url: '/api/shop/images/P0046.jpg', tag: '' },
  { id: 'P0047', name: '智能手表运动版', price: 1003.1, category: '3C数码', image_url: '/api/shop/images/P0047.jpg', tag: '' },
  { id: 'P0048', name: '移动固态硬盘1TB', price: 526.8, category: '3C数码', image_url: '/api/shop/images/P0048.jpg', tag: '' },
  { id: 'P0049', name: '网络摄像头1080P', price: 114.1, category: '3C数码', image_url: '/api/shop/images/P0049.jpg', tag: '' },
  { id: 'P0050', name: '电脑音箱2.0', price: 494.6, category: '3C数码', image_url: '/api/shop/images/P0050.jpg', tag: '' },
  { id: 'P0051', name: '触控笔平板用', price: 136.2, category: '3C数码', image_url: '/api/shop/images/P0051.jpg', tag: '' },
  { id: 'P0052', name: '游戏手柄无线', price: 275.0, category: '3C数码', image_url: '/api/shop/images/P0052.jpg', tag: '' },
  { id: 'P0053', name: '行车记录仪4K', price: 489.7, category: '3C数码', image_url: '/api/shop/images/P0053.jpg', tag: '' },
  { id: 'P0054', name: '充电宝20000mAh', price: 150.1, category: '3C数码', image_url: '/api/shop/images/P0054.jpg', tag: '' },
  { id: 'P0055', name: '数据线三合一', price: 37.4, category: '3C数码', image_url: '/api/shop/images/P0055.jpg', tag: '' },
  { id: 'P0056', name: '手机稳定器', price: 679.7, category: '3C数码', image_url: '/api/shop/images/P0056.jpg', tag: '' },
  { id: 'P0057', name: '平板保护套', price: 100.8, category: '3C数码', image_url: '/api/shop/images/P0057.jpg', tag: '' },
  { id: 'P0058', name: '耳机放大器', price: 553.0, category: '3C数码', image_url: '/api/shop/images/P0058.jpg', tag: '' },
  { id: 'P0059', name: 'NAS网络存储', price: 1482.3, category: '3C数码', image_url: '/api/shop/images/P0059.jpg', tag: '' },
  { id: 'P0060', name: '无线网卡WiFi6', price: 189.1, category: '3C数码', image_url: '/api/shop/images/P0060.jpg', tag: '' },
  { id: 'P0061', name: '北欧简约台灯', price: 197.8, category: '家居生活', image_url: '/api/shop/images/P0061.jpg', tag: '' },
  { id: 'P0062', name: '记忆棉枕头', price: 161.6, category: '家居生活', image_url: '/api/shop/images/P0062.jpg', tag: '' },
  { id: 'P0063', name: '全棉四件套', price: 404.4, category: '家居生活', image_url: '/api/shop/images/P0063.jpg', tag: '' },
  { id: 'P0064', name: '厨房刀具套装', price: 343.4, category: '家居生活', image_url: '/api/shop/images/P0064.jpg', tag: '' },
  { id: 'P0065', name: '收纳箱大号3个', price: 121.9, category: '家居生活', image_url: '/api/shop/images/P0065.jpg', tag: '' },
  { id: 'P0066', name: '智能马桶盖', price: 1162.5, category: '家居生活', image_url: '/api/shop/images/P0066.jpg', tag: '' },
  { id: 'P0067', name: '浴室置物架', price: 77.7, category: '家居生活', image_url: '/api/shop/images/P0067.jpg', tag: '' },
  { id: 'P0068', name: '香薰蜡烛礼盒', price: 151.2, category: '家居生活', image_url: '/api/shop/images/P0068.jpg', tag: '' },
  { id: 'P0069', name: '扫地机器人', price: 2301.2, category: '家居生活', image_url: '/api/shop/images/P0069.jpg', tag: '' },
  { id: 'P0070', name: '加湿器家用', price: 165.1, category: '家居生活', image_url: '/api/shop/images/P0070.jpg', tag: '' },
  { id: 'P0071', name: '保温杯500ml', price: 86.7, category: '家居生活', image_url: '/api/shop/images/P0071.jpg', tag: '' },
  { id: 'P0072', name: '折叠晾衣架', price: 120.3, category: '家居生活', image_url: '/api/shop/images/P0072.jpg', tag: '' },
  { id: 'P0073', name: '窗帘遮光定制', price: 254.9, category: '家居生活', image_url: '/api/shop/images/P0073.jpg', tag: '' },
  { id: 'P0074', name: '地毯客厅', price: 523.5, category: '家居生活', image_url: '/api/shop/images/P0074.jpg', tag: '' },
  { id: 'P0075', name: '绿植盆栽绿萝', price: 58.9, category: '家居生活', image_url: '/api/shop/images/P0075.jpg', tag: '' },
  { id: 'P0076', name: '衣架收纳神器', price: 54.9, category: '家居生活', image_url: '/api/shop/images/P0076.jpg', tag: '' },
  { id: 'P0077', name: '电动晾衣架', price: 680.0, category: '家居生活', image_url: '/api/shop/images/P0077.jpg', tag: '' },
  { id: 'P0078', name: '厨房收纳架', price: 145.0, category: '家居生活', image_url: '/api/shop/images/P0078.jpg', tag: '' },
  { id: 'P0079', name: '窗帘杆套装', price: 139.5, category: '家居生活', image_url: '/api/shop/images/P0079.jpg', tag: '' },
  { id: 'P0080', name: '门后挂钩免打孔', price: 22.3, category: '家居生活', image_url: '/api/shop/images/P0080.jpg', tag: '' },
  { id: 'P0081', name: '新疆红枣500g', price: 47.0, category: '食品生鲜', image_url: '/api/shop/images/P0081.jpg', tag: '' },
  { id: 'P0082', name: '云南小粒咖啡', price: 88.6, category: '食品生鲜', image_url: '/api/shop/images/P0082.jpg', tag: '' },
  { id: 'P0083', name: '海鲜大礼包', price: 314.4, category: '食品生鲜', image_url: '/api/shop/images/P0083.jpg', tag: '' },
  { id: 'P0084', name: '进口红酒750ml', price: 298.2, category: '食品生鲜', image_url: '/api/shop/images/P0084.jpg', tag: '' },
  { id: 'P0085', name: '有机蔬菜礼盒', price: 91.6, category: '食品生鲜', image_url: '/api/shop/images/P0085.jpg', tag: '' },
  { id: 'P0086', name: '手工曲奇饼干', price: 82.0, category: '食品生鲜', image_url: '/api/shop/images/P0086.jpg', tag: '' },
  { id: 'P0087', name: '天然蜂蜜500g', price: 106.6, category: '食品生鲜', image_url: '/api/shop/images/P0087.jpg', tag: '' },
  { id: 'P0088', name: '内蒙古牛肉干', price: 130.4, category: '食品生鲜', image_url: '/api/shop/images/P0088.jpg', tag: '' },
  { id: 'P0089', name: '芒果干泰国', price: 59.0, category: '食品生鲜', image_url: '/api/shop/images/P0089.jpg', tag: '' },
  { id: 'P0090', name: '坚果每日装30袋', price: 130.3, category: '食品生鲜', image_url: '/api/shop/images/P0090.jpg', tag: '' },
  { id: 'P0091', name: '普洱茶饼357g', price: 157.7, category: '食品生鲜', image_url: '/api/shop/images/P0091.jpg', tag: '' },
  { id: 'P0092', name: '进口橄榄油1L', price: 109.8, category: '食品生鲜', image_url: '/api/shop/images/P0092.jpg', tag: '' },
  { id: 'P0093', name: '螺蛳粉5包', price: 55.3, category: '食品生鲜', image_url: '/api/shop/images/P0093.jpg', tag: '' },
  { id: 'P0094', name: '即食海参500g', price: 687.8, category: '食品生鲜', image_url: '/api/shop/images/P0094.jpg', tag: '' },
  { id: 'P0095', name: '芝士蛋糕6寸', price: 101.5, category: '食品生鲜', image_url: '/api/shop/images/P0095.jpg', tag: '' },
  { id: 'P0096', name: '冻干草莓脆', price: 55.1, category: '食品生鲜', image_url: '/api/shop/images/P0096.jpg', tag: '' },
  { id: 'P0097', name: '辣椒酱农家自制', price: 44.3, category: '食品生鲜', image_url: '/api/shop/images/P0097.jpg', tag: '' },
  { id: 'P0098', name: '燕麦片早餐1kg', price: 63.4, category: '食品生鲜', image_url: '/api/shop/images/P0098.jpg', tag: '' },
  { id: 'P0099', name: '龙井茶叶250g', price: 173.8, category: '食品生鲜', image_url: '/api/shop/images/P0099.jpg', tag: '' },
  { id: 'P0100', name: '即食燕窝6瓶', price: 360.8, category: '食品生鲜', image_url: '/api/shop/images/P0100.jpg', tag: '' },
  { id: 'P0101', name: '玻尿酸精华液', price: 343.5, category: '美妆个护', image_url: '/api/shop/images/P0101.jpg', tag: '' },
  { id: 'P0102', name: '氨基酸洗面奶', price: 104.9, category: '美妆个护', image_url: '/api/shop/images/P0102.jpg', tag: '' },
  { id: 'P0103', name: '防晒霜SPF50+', price: 91.1, category: '美妆个护', image_url: '/api/shop/images/P0103.jpg', tag: '' },
  { id: 'P0104', name: '口红丝绒哑光', price: 243.2, category: '美妆个护', image_url: '/api/shop/images/P0104.jpg', tag: '' },
  { id: 'P0105', name: '淡化黑眼圈眼霜', price: 360.4, category: '美妆个护', image_url: '/api/shop/images/P0105.jpg', tag: '' },
  { id: 'P0106', name: '卸妆水500ml', price: 83.6, category: '美妆个护', image_url: '/api/shop/images/P0106.jpg', tag: '' },
  { id: 'P0107', name: '补水面膜30片', price: 155.7, category: '美妆个护', image_url: '/api/shop/images/P0107.jpg', tag: '' },
  { id: 'P0108', name: '淡香香水50ml', price: 224.7, category: '美妆个护', image_url: '/api/shop/images/P0108.jpg', tag: '' },
  { id: 'P0109', name: '护发精油100ml', price: 178.8, category: '美妆个护', image_url: '/api/shop/images/P0109.jpg', tag: '' },
  { id: 'P0110', name: '电动洁面仪', price: 265.5, category: '美妆个护', image_url: '/api/shop/images/P0110.jpg', tag: '' },
  { id: 'P0111', name: '保湿身体乳', price: 68.0, category: '美妆个护', image_url: '/api/shop/images/P0111.jpg', tag: '' },
  { id: 'P0112', name: '防水眉笔', price: 66.9, category: '美妆个护', image_url: '/api/shop/images/P0112.jpg', tag: '' },
  { id: 'P0113', name: '纤长睫毛膏', price: 84.9, category: '美妆个护', image_url: '/api/shop/images/P0113.jpg', tag: '' },
  { id: 'P0114', name: '素颜霜50g', price: 137.5, category: '美妆个护', image_url: '/api/shop/images/P0114.jpg', tag: '' },
  { id: 'P0115', name: '持久指甲油', price: 56.9, category: '美妆个护', image_url: '/api/shop/images/P0115.jpg', tag: '' },
  { id: 'P0116', name: '头皮护理精华', price: 253.1, category: '美妆个护', image_url: '/api/shop/images/P0116.jpg', tag: '' },
  { id: 'P0117', name: '男士洁面乳', price: 94.6, category: '美妆个护', image_url: '/api/shop/images/P0117.jpg', tag: '' },
  { id: 'P0118', name: '儿童防晒霜', price: 128.7, category: '美妆个护', image_url: '/api/shop/images/P0118.jpg', tag: '' },
  { id: 'P0119', name: '护手霜礼盒', price: 67.7, category: '美妆个护', image_url: '/api/shop/images/P0119.jpg', tag: '' },
  { id: 'P0120', name: '精油沐浴露', price: 90.6, category: '美妆个护', image_url: '/api/shop/images/P0120.jpg', tag: '' },
]

export const productsById = Object.fromEntries(products.map((p) => [p.id, p]))

// 主题市场分类（参照设计稿）
export const categories = [
  '手机数码', '电脑办公', '家用电器', '服装鞋包',
  '美妆个护', '家居家装', '食品生鲜', '运动户外'
]

// 热门标签（参照设计稿）
export const hotTags = [
  '热销', '新品', '促销', '限时特惠', '品牌精选', '高端',
  '性价比', '时尚', '实用', '智能', '环保', '健康'
]

// 优惠券（演示）
export const coupons = [
  { id: 'cp01', amount: 20, condition: '满99可用', scope: '新人专享', color: '#ff8a3d' },
  { id: 'cp02', amount: 30, condition: '满199可用', scope: '全场通用', color: '#1677ff' },
  { id: 'cp03', amount: 80, condition: '满499可用', scope: '家电专场', color: '#1c9d55' },
  { id: 'cp04', amount: 150, condition: '满999可用', scope: '手机数码专享', color: '#7a5cff' }
]

// 消息通知（演示）
export const notices = [
  { id: 'n01', type: '公告', title: '近期物流高峰期，请您耐心等待', time: '2026-09-15 10:20' },
  { id: 'n02', type: '活动', title: '限时特惠专区上线，家电低至 5 折', time: '2026-09-14 18:30' },
  { id: 'n03', type: '客服', title: '您的售后工单已处理完成，请查收', time: '2026-09-13 15:40' },
  { id: 'n04', type: '系统', title: 'AI 智能客服已接入售后知识库，支持 7×24 小时咨询', time: '2026-09-12 09:00' }
]

// ============ 购物车状态（Demo：localStorage 持久化，刷新/跨页保留） ============
// 联调说明：商品可能来自后端 /api/shop（B 数据 id 如 P0001，不在本地 products 内），
// 因此购物车条目保存「商品快照」（name/price/category/bg/image_url），购物车页优先读快照展示。
// 2026-09-18 修复：默认购物车不再预置演示商品（此前预置的海尔/三星属本地演示商品，结算页会拒绝，
// 造成「购物车里放着不能买的商品」的困惑）；清空操作会持久化到 localStorage（不再刷新后恢复）。
const CART_KEY = 'zhida_cart'
const DEFAULT_CART = []

function loadCart() {
  try {
    const raw = localStorage.getItem(CART_KEY)
    if (raw) {
      const list = JSON.parse(raw)
      // 2026-09-18 修复：接受空数组（用户清空后保持空），不再因空数组回退默认
      if (Array.isArray(list)) return list
    }
  } catch (e) { /* 忽略损坏数据 */ }
  return DEFAULT_CART.map((i) => ({ ...i }))
}

function saveCart() {
  try {
    // 持久化商品快照，保证刷新后购物车仍能正确展示（含后端商品）
    localStorage.setItem(CART_KEY, JSON.stringify(cartItems.map((i) => ({
      id: i.id, qty: i.qty, name: i.name, price: i.price, category: i.category, bg: i.bg, image_url: i.image_url
    }))))
  } catch (e) { /* 忽略 */ }
}

export const cartItems = reactive(loadCart())

export const cartCount = computed(() => cartItems.reduce((s, i) => s + i.qty, 0))
export const cartTotal = computed(() =>
  cartItems.reduce((s, i) => s + ((i.price != null ? i.price : (productsById[i.id]?.price || 0)) * i.qty), 0)
)

/** 加购：传入商品对象（含快照字段）或商品 id（仅本地商品） */
export function addToCart(item) {
  const id = typeof item === 'string' ? item : item.id
  const exist = cartItems.find((i) => i.id === id)
  if (exist) {
    exist.qty += 1
    // 快照以最新商品信息为准（2026-09-18 补 image_url：后端商品购物车显示真实主图）
    if (typeof item === 'object') {
      if (item.name) exist.name = item.name
      if (item.price != null) exist.price = item.price
      if (item.category) exist.category = item.category
      if (item.bg) exist.bg = item.bg
      if (item.image_url) exist.image_url = item.image_url
    }
  } else if (typeof item === 'object') {
    cartItems.push({ id: item.id, qty: 1, name: item.name, price: item.price, category: item.category, bg: item.bg, image_url: item.image_url })
  } else {
    cartItems.push({ id: item, qty: 1 })
  }
  saveCart()
}

/** 清空购物车（2026-09-18 修复：写入 localStorage，刷新后保持空） */
export function clearCart() {
  cartItems.splice(0, cartItems.length)
  saveCart()
}

export function setQty(id, qty) {
  const item = cartItems.find((i) => i.id === id)
  if (!item) return
  if (qty <= 0) {
    const idx = cartItems.findIndex((i) => i.id === id)
    cartItems.splice(idx, 1)
  } else {
    item.qty = qty
  }
  saveCart()
}
