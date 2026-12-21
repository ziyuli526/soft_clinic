import { useEffect, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Empty,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Spin,
  Typography,
  message,
} from 'antd';
import type { StaffAppointment } from '../types/staff';
import type {
  CreateDoctorRecordRequest,
  DoctorMedicalRecord,
  DoctorMedicine,
  DoctorPrescriptionRequestItem,
} from '../types/doctor';
import {
  createDoctorRecord,
  getDoctorMedicines,
  getPatientMedicalRecords,
  updateDoctorRecord,
} from '../services/doctor';

interface DoctorRecordModalProps {
  appointment: StaffAppointment | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
}

interface RecordFormValues {
  diagnosis: string;
  notes?: string;
}

export function DoctorRecordModal({ appointment, onClose, onSaved }: DoctorRecordModalProps) {
  const [form] = Form.useForm<RecordFormValues>();
  const [records, setRecords] = useState<DoctorMedicalRecord[]>([]);
  const [currentRecord, setCurrentRecord] = useState<DoctorMedicalRecord>();
  const [medicines, setMedicines] = useState<DoctorMedicine[]>([]);
  const [prescriptions, setPrescriptions] = useState<DoctorPrescriptionRequestItem[]>([]);
  const [initialPrescriptionValue, setInitialPrescriptionValue] = useState('[]');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [medicineSearchLoading, setMedicineSearchLoading] = useState(false);

  useEffect(() => {
    let active = true;
    if (!appointment) return () => { active = false; };
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const [recordResult, medicineResult] = await Promise.all([
          getPatientMedicalRecords(appointment.patient.patient_id),
          getDoctorMedicines({ page: 1, per_page: 100 }),
        ]);
        if (!active) return;
        const existing = recordResult.data.find((item) => item.appt_id === appointment.appt_id);
        setRecords(recordResult.data);
        setCurrentRecord(existing);
        setMedicines(medicineResult.data);
        const existingPrescriptions = existing?.prescriptions.map((item) => ({
          medicine_id: item.medicine_id,
          dosage: item.dosage,
          days: item.days,
        })) ?? [];
        setPrescriptions(existingPrescriptions);
        setInitialPrescriptionValue(JSON.stringify(existingPrescriptions));
        form.setFieldsValue({
          diagnosis: existing?.diagnosis ?? '',
          notes: existing?.notes ?? '',
        });
      } catch (loadError) {
        if (active) setError(loadError instanceof Error ? loadError.message : '載入病歷資料失敗');
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => { active = false; };
  }, [appointment, form]);

  const searchMedicines = async (keyword: string) => {
    setMedicineSearchLoading(true);
    try {
      const result = await getDoctorMedicines({ keyword, page: 1, per_page: 100 });
      setMedicines(result.data);
    } catch (searchError) {
      message.error(searchError instanceof Error ? searchError.message : '搜尋藥品失敗');
    } finally {
      setMedicineSearchLoading(false);
    }
  };

  const submit = async (values: RecordFormValues) => {
    if (!appointment) return;
    const payload: CreateDoctorRecordRequest = {
      appt_id: appointment.appt_id,
      diagnosis: values.diagnosis,
      notes: values.notes || null,
      prescriptions,
    };
    setSaving(true);
    try {
      if (currentRecord) {
        await updateDoctorRecord(currentRecord.record_id, {
          diagnosis: payload.diagnosis,
          notes: payload.notes,
          ...(JSON.stringify(prescriptions) !== initialPrescriptionValue
            ? { prescriptions }
            : {}),
        });
        message.success('病歷已更新');
      } else {
        await createDoctorRecord(payload);
        message.success('看診紀錄已建立');
      }
      await onSaved();
      onClose();
    } catch (saveError) {
      message.error(saveError instanceof Error ? saveError.message : '儲存病歷失敗');
    } finally {
      setSaving(false);
    }
  };

  const updatePrescription = (
    index: number,
    changes: Partial<DoctorPrescriptionRequestItem>
  ) => {
    setPrescriptions((current) => current.map((item, itemIndex) =>
      itemIndex === index ? { ...item, ...changes } : item
    ));
  };

  return (
    <Modal
      title={`病歷與處方｜${appointment?.patient.name ?? ''}`}
      open={Boolean(appointment)}
      onCancel={onClose}
      width={760}
      footer={null}
      destroyOnHidden
    >
      {loading ? <Spin tip="載入病歷與藥品..."><div style={{ minHeight: 80, minWidth: 200 }} /></Spin> : (
        <Space direction="vertical" size="middle" style={{ display: 'flex' }}>
          {error && <Alert type="error" showIcon message={error} />}

          <Card size="small" title="過往病歷">
            {records.filter((record) => record.appt_id !== appointment?.appt_id).length === 0 ? (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="沒有其他病歷" />
            ) : (
              <Space direction="vertical" style={{ width: '100%' }}>
                {records
                  .filter((record) => record.appt_id !== appointment?.appt_id)
                  .map((record) => (
                    <Card key={record.record_id} size="small">
                      <Typography.Text strong>
                        {record.schedule.schedule_date}｜{record.schedule.department.name}
                      </Typography.Text>
                      <div>診斷：{record.diagnosis}</div>
                      {record.notes && <div>醫囑：{record.notes}</div>}
                      {record.prescriptions.length > 0 && (
                        <div>處方：{record.prescriptions.map((item) => `${item.name} ${item.dosage}（${item.days} 天）`).join('、')}</div>
                      )}
                    </Card>
                  ))}
              </Space>
            )}
          </Card>

          <Card size="small" title={currentRecord ? '編輯本次看診紀錄' : '建立本次看診紀錄'}>
            <Form form={form} layout="vertical" onFinish={submit}>
              <Form.Item
                name="diagnosis"
                label="診斷"
                rules={[{ required: true, whitespace: true, message: '請輸入診斷' }]}
              >
                <Input.TextArea rows={3} maxLength={65535} />
              </Form.Item>
              <Form.Item name="notes" label="醫囑">
                <Input.TextArea rows={3} maxLength={65535} />
              </Form.Item>

              <Typography.Text strong>處方</Typography.Text>
              {prescriptions.map((item, index) => (
                <Space key={`${item.medicine_id}-${index}`} align="start" wrap style={{ display: 'flex', marginTop: 10 }}>
                  <Select
                    showSearch
                    filterOption={false}
                    loading={medicineSearchLoading}
                    style={{ width: 250 }}
                    placeholder="搜尋使用中藥品"
                    value={item.medicine_id}
                    onSearch={(value) => void searchMedicines(value)}
                    onChange={(medicineId) => updatePrescription(index, { medicine_id: medicineId })}
                    options={medicines.map((medicine) => ({
                      value: medicine.medicine_id,
                      label: `${medicine.name}（${medicine.unit}）`,
                      disabled: prescriptions.some((row, rowIndex) => rowIndex !== index && row.medicine_id === medicine.medicine_id),
                    }))}
                  />
                  <Input
                    style={{ width: 190 }}
                    maxLength={255}
                    placeholder="用法用量"
                    value={item.dosage}
                    onChange={(event) => updatePrescription(index, { dosage: event.target.value })}
                  />
                  <InputNumber
                    min={1}
                    max={365}
                    style={{ width: 110 }}
                    addonAfter="天"
                    value={item.days}
                    onChange={(days) => updatePrescription(index, { days: days ?? 1 })}
                  />
                  <Button danger onClick={() => setPrescriptions((current) => current.filter((_, i) => i !== index))}>
                    移除
                  </Button>
                </Space>
              ))}
              <Button
                style={{ marginTop: 12 }}
                onClick={() => setPrescriptions((current) => [...current, { medicine_id: medicines[0]?.medicine_id ?? 0, dosage: '', days: 1 }])}
                disabled={medicines.length === 0}
              >
                新增藥品
              </Button>
              {medicines.length === 0 && <Typography.Text type="secondary" style={{ marginLeft: 10 }}>目前沒有可開立的使用中藥品</Typography.Text>}
              {prescriptions.some((item) => item.medicine_id === 0 || !item.dosage.trim()) && (
                <Alert type="warning" showIcon message="每筆處方都需選擇藥品並填寫用法用量；天數須為 1 至 365 天。" style={{ marginTop: 12 }} />
              )}
              <Space style={{ marginTop: 20 }}>
                <Button onClick={onClose}>取消</Button>
                <Button
                  type="primary"
                  htmlType="submit"
                  loading={saving}
                  disabled={prescriptions.some((item) => item.medicine_id === 0 || !item.dosage.trim() || item.days < 1 || item.days > 365)}
                >
                  儲存病歷
                </Button>
              </Space>
            </Form>
          </Card>
        </Space>
      )}
    </Modal>
  );
}
