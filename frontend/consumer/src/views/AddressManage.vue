<template>
  <div class="address-page">
    <SubPageHeader title="我的地址">
      <template #right>
        <span class="add-btn" @click="openEdit()">＋ 新增</span>
      </template>
    </SubPageHeader>

    <!-- 地址列表 -->
    <div v-if="list.length" class="addr-list">
      <div v-for="a in list" :key="a.address_id" class="addr-card" :class="{ on: a.is_default }">
        <div class="addr-main" @click="a.is_default ? null : setDefault(a)">
          <div class="row1">
            <span class="receiver">{{ a.receiver }}</span>
            <span class="phone">{{ a.phone }}</span>
            <el-tag v-if="a.tag" size="small" type="primary" class="tag">{{ a.tag }}</el-tag>
            <el-tag v-if="a.is_default" size="small" type="success" class="tag">默认</el-tag>
          </div>
          <div class="full">{{ a.full }}</div>
        </div>
        <div class="addr-ops">
          <span class="op" @click="openEdit(a)">编辑</span>
          <span class="op" @click="remove(a)">删除</span>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else class="empty">
      <p>还没有收货地址</p>
      <p class="muted">新增一个地址，下单时可直接选择</p>
      <button class="go-add" @click="openEdit()">＋ 新增地址</button>
    </div>

    <!-- 新增 / 编辑抽屉 -->
    <el-drawer v-model="drawer" :title="editing ? '编辑地址' : '新增地址'" size="380px">
      <div class="drawer-body">
        <div class="field">
          <label>收货人 *</label>
          <el-input v-model="form.receiver" placeholder="收货人姓名" maxlength="20" />
        </div>
        <div class="field">
          <label>手机号 *</label>
          <el-input v-model="form.phone" placeholder="11 位手机号" maxlength="11" />
        </div>
        <div class="field">
          <label>省 / 市 / 区</label>
          <div class="region">
            <el-input v-model="form.province" placeholder="省" maxlength="10" />
            <el-input v-model="form.city" placeholder="市" maxlength="10" />
            <el-input v-model="form.district" placeholder="区" maxlength="10" />
          </div>
        </div>
        <div class="field">
          <label>详细地址 *</label>
          <el-input v-model="form.detail" type="textarea" :rows="2" placeholder="街道、门牌号等" maxlength="120" />
        </div>
        <div class="field">
          <label>标签（可选）</label>
          <div class="tags">
            <span v-for="t in ['家', '公司', '学校']" :key="t" class="tag-opt"
                  :class="{ on: form.tag === t }" @click="form.tag = form.tag === t ? '' : t">{{ t }}</span>
          </div>
        </div>
        <el-button type="primary" class="save-btn" :loading="saving" @click="save">保 存</el-button>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
// 收货地址管理页（C 侧 Demo，2026-09-15）：列表 / 新增 / 编辑 / 删除 / 设默认
// 对接 /api/shop/address/*；首个地址自动设为默认；删除默认地址后剩余最早地址自动升默认
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { createAddress, deleteAddress, fetchAddresses, setDefaultAddress, updateAddress } from '../api/shop'

const list = ref([])
const drawer = ref(false)
const saving = ref(false)
const editing = ref(null) // null=新增；对象=编辑
const form = reactive({ receiver: '', phone: '', province: '', city: '', district: '', detail: '', tag: '' })

onMounted(load)

async function load() {
  try {
    const data = await fetchAddresses()
    list.value = data.items || []
  } catch (e) { /* 拦截器已提示 */ }
}

function openEdit(addr) {
  editing.value = addr || null
  Object.assign(form, addr
    ? { receiver: addr.receiver, phone: addr.phone, province: addr.province, city: addr.city,
        district: addr.district, detail: addr.detail, tag: addr.tag || '' }
    : { receiver: '', phone: '', province: '', city: '', district: '', detail: '', tag: '' })
  drawer.value = true
}

async function save() {
  if (!form.receiver.trim() || !form.phone.trim() || !form.detail.trim()) {
    ElMessage.warning('收货人、手机号、详细地址为必填项')
    return
  }
  saving.value = true
  try {
    const payload = {
      receiver: form.receiver.trim(),
      phone: form.phone.trim(),
      province: form.province.trim(),
      city: form.city.trim(),
      district: form.district.trim(),
      detail: form.detail.trim(),
      tag: form.tag
    }
    if (editing.value) await updateAddress(editing.value.address_id, payload)
    else await createAddress(payload)
    ElMessage.success(editing.value ? '地址已更新' : '地址已添加')
    drawer.value = false
    await load()
  } catch (e) { /* 拦截器已提示 */ } finally {
    saving.value = false
  }
}

async function setDefault(a) {
  try {
    await setDefaultAddress(a.address_id)
    ElMessage.success('已设为默认地址')
    await load()
  } catch (e) { /* 拦截器已提示 */ }
}

async function remove(a) {
  try {
    await ElMessageBox.confirm(`确认删除地址「${a.receiver} ${a.full}」？`, '删除地址', { type: 'warning' })
    await deleteAddress(a.address_id)
    ElMessage.success('地址已删除')
    await load()
  } catch (e) { /* 取消或失败：忽略 */ }
}
</script>

<style scoped>
.address-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 40px; }
.add-btn { font-size: 13px; color: #1677ff; cursor: pointer; }
.add-btn:hover { color: #3d8cff; }
.addr-list { max-width: 640px; margin: 16px auto 0; padding: 0 16px; }
.addr-card {
  background: #fff;
  border-radius: 12px;
  border: 1px solid #eef0f5;
  padding: 16px;
  margin-bottom: 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.addr-card.on { border-color: #1677ff; box-shadow: 0 0 0 1px #1677ff inset; }
.addr-main { flex: 1; min-width: 0; cursor: pointer; }
.row1 { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.receiver { font-size: 15px; font-weight: 700; color: #1f2d3d; }
.phone { font-size: 13px; color: #7a8699; }
.full { font-size: 13px; color: #4b5565; margin-top: 6px; line-height: 1.5; }
.addr-ops { display: flex; gap: 14px; flex-shrink: 0; }
.op { font-size: 13px; color: #1677ff; cursor: pointer; }
.op:hover { color: #3d8cff; }
.empty { text-align: center; margin-top: 100px; color: #333; font-size: 15px; }
.empty .muted { color: #9aa3b5; font-size: 13px; margin-top: 8px; }
.go-add {
  margin-top: 18px;
  height: 36px;
  padding: 0 26px;
  border: none;
  border-radius: 18px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}
.drawer-body { padding: 0 4px; }
.field { margin-bottom: 18px; }
.field label { display: block; font-size: 13px; color: #4b5565; margin-bottom: 8px; font-weight: 600; }
.region { display: flex; gap: 8px; }
.tags { display: flex; gap: 10px; }
.tag-opt {
  padding: 5px 16px;
  border-radius: 14px;
  background: #f5f7fa;
  color: #4b5565;
  font-size: 13px;
  cursor: pointer;
}
.tag-opt.on { background: #eaf2ff; color: #1677ff; font-weight: 600; }
.save-btn { width: 100%; height: 40px; }
</style>
