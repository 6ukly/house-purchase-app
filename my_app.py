import streamlit as st
import pandas as pd

# ----------------------------------------------------------- 
# 1. 앱 설정 및 데이터베이스 정의
# -----------------------------------------------------------

st.set_page_config(layout="wide")

# 지역별 규제 상태를 정의한 데이터베이스
# 지역 규제는 수시로 변경되므로, 정기적인 업데이트가 필요합니다.
region_regulation = {
    "서울특별시": "투기과열지구",
    "광주광역시": "비규제지역",
}

# -----------------------------------------------------------
# 2. 핵심 계산 함수 정의 (DSR, LTV)
# -----------------------------------------------------------

def calculate_dsr_loan_limit(income, existing_debt, credit_score, loan_term, employment_type):
    """
    DSR 기반 대출 한도를 계산하는 함수.
    사용자의 소득, 기존 부채, 신용 점수 등을 기반으로 대출 가능 금액을 역산합니다.
    """
    # 1. DSR 허용 비율 결정 (신용 점수와 고용 형태에 따라 차등 적용)
    if credit_score >= 850 and employment_type == "정규직":
        dsr_ratio = 0.40
    elif credit_score >= 850:
        dsr_ratio = 0.35
    elif credit_score >= 700 and employment_type == "정규직":
        dsr_ratio = 0.35
    elif credit_score >= 700:
        dsr_ratio = 0.30
    else:
        dsr_ratio = 0.25

    # 2. 연간 상환 여력 계산 (만원 단위)
    annual_repayment_capacity = (income * dsr_ratio) - existing_debt
    if annual_repayment_capacity < 0:
        return 0
    
    # 3. 월 상환 가능액으로 변환
    monthly_repayment = annual_repayment_capacity / 12

    # 4. 대출 금액 역산 (금리 4.5% 가정)
    estimated_interest_rate = 0.045
    monthly_rate = estimated_interest_rate / 12
    n_months = loan_term * 12

    if monthly_rate == 0:
        loan_amount = monthly_repayment * n_months
    else:
        loan_amount = monthly_repayment * ((1 - (1 + monthly_rate) ** -n_months) / monthly_rate)
        
    return loan_amount

def calculate_ltv_loan_limit(house_price, region, is_first_time_buyer):
    """
    LTV 기반 대출 한도를 계산하는 함수.
    주택 가격과 지역 규제, 정책 우대 등을 반영합니다.
    """
    # 1. 지역명으로 규제 상태를 조회 (데이터베이스 활용)
    regulation_status = region_regulation.get(region, "비규제지역")
    
    # 2. 지역별 기본 LTV 비율 설정 (9억 이하 기준)
    if regulation_status == "투기과열지구":
        base_ltv = 0.40
    elif regulation_status == "조정대상지역":
        base_ltv = 0.50
    else:  # 비규제지역
        base_ltv = 0.70

    # 3. 정책 우대사항 가산
    bonus_ltv = 0.10 if is_first_time_buyer else 0.0
    final_ltv = base_ltv + bonus_ltv
    
    # 4. LTV 기준 대출 한도 산정 (9억 초과 시 차등 적용)
    if house_price > 90000 and regulation_status in ["투기과열지구", "조정대상지역"]:
        ltv_limit = (90000 * (base_ltv + bonus_ltv)) + ((house_price - 90000) * 0.20)
    else:
        ltv_limit = house_price * final_ltv
    
    return ltv_limit

# -----------------------------------------------------------
# 3. 사용자 인터페이스 (UI)
# -----------------------------------------------------------

st.title("나만의 주택 구매 계획 🏠")

st.header("1. 나의 재정 상황 입력")
annual_income = st.number_input("연 소득 (세전, 만원)", min_value=1000, step=100)
total_asset = st.number_input("보유 자산 총액 (만원)", min_value=0, step=100)
existing_debt = st.number_input("기존 부채 (총 연 상환액, 만원)", min_value=0, step=10)
credit_score = st.number_input("신용 점수 (NICE 기준)", min_value=1, max_value=1000)
employment_type = st.selectbox("고용 형태", ("정규직", "계약직", "프리랜서", "기타"))

st.header("2. 주택 희망 조건 입력")
house_price = st.number_input("희망 주택 가격 (상한선, 만원)", min_value=1000, step=100)
region = st.selectbox("희망 지역", ["서울특별시", "광주광역시"])
loan_term = st.selectbox("희망 대출 기간 (년)", (10, 20, 30))
first_time_buyer = st.checkbox("생애 최초 주택 구매자이신가요?")

# -----------------------------------------------------------
# 4. 버튼 클릭 시 실행 로직 (파이프라인의 완성)
# -----------------------------------------------------------

if st.button("내 주택 구매 플랜 보기"):
    st.write("버튼이 눌렸습니다. 모든 계산을 시작합니다!")

    # DSR 한도 계산
    dsr_limit = calculate_dsr_loan_limit(annual_income, existing_debt, credit_score, loan_term, employment_type)
    
    # LTV 한도 계산
    ltv_limit = calculate_ltv_loan_limit(house_price, region, first_time_buyer)
    
    # 최종 대출 한도 결정 (두 값 중 더 낮은 금액)
    final_loan_limit = min(dsr_limit, ltv_limit)
    
    # 총 구매 예산 계산 (최종 한도 + 자기자본)
    total_budget = final_loan_limit + total_asset

    st.subheader("계산 결과")
    st.metric(label="DSR 기반 대출 가능 금액", value=f"{int(dsr_limit):,} 만원")
    st.metric(label="LTV 기반 대출 가능 금액", value=f"{int(ltv_limit):,} 만원")
    st.markdown("---")
    st.metric(label="최종 대출 가능 금액", value=f"{int(final_loan_limit):,} 만원", delta="두 한도 중 더 낮은 값으로 결정됩니다.", delta_color="off")
    st.metric(label="총 구매 가능 예산", value=f"{int(total_budget):,} 만원", delta="최종 대출금 + 보유 자산")

    # --- 맞춤형 매물 추천 로직 ---
    st.header("🏠 맞춤형 매물 추천 결과")
    try:
        df_apt = pd.read_csv(f'{region}.csv', encoding='utf-8') 
        # '거래금액(만원)' 컬럼의 데이터 타입을 숫자로 변환합니다.
        df_apt['거래금액(만원)'] = df_apt['거래금액(만원)'].str.replace(',', '').astype(float)
        
        # '총 구매 가능 예산'을 기준으로 매물 필터링
        filtered_df = df_apt[
            (df_apt['거래금액(만원)'] <= total_budget) & 
            (df_apt['시도'].str.startswith(region))
        ]

        if not filtered_df.empty:
            st.write(f"총 구매 예산 **{int(total_budget):,}만 원**에 맞는 매물을 찾았습니다.")
            st.dataframe(filtered_df[['단지명', '전용면적(㎡)', '거래금액(만원)', '건축년도']])
        else:
            st.warning("조건에 맞는 매물이 없습니다. 예산 또는 지역을 조정해 보세요.")
    except FileNotFoundError:
        st.error(f"⚠️ '{region}.csv' 파일을 찾을 수 없습니다. 파일 이름을 확인하거나, 앱(my_app.py)과 같은 폴더에 있는지 확인해 주세요.")
        st.stop()